import os
import shutil
import time
import tempfile
import uuid
from typing import Optional

# 导入 Docker SDK
import docker
from docker.errors import ImageNotFound, ContainerError, APIError
# 导入 ReadTimeout
from requests.exceptions import ReadTimeout
from models import ExecutionResponse, StatusLiteral

# -----------------------------------
# 配置常量
# -----------------------------------
JUDGE_IMAGE = "gcc"
TIMEOUT_SECONDS = 2
MEMORY_LIMIT_MB = 128


def _read_file_content(file_path: str) -> str:
    """安全地读取文件内容，处理编码错误。"""
    if os.path.exists(file_path):
        with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
            return f.read()
    return ""


def _parse_results(temp_dir: str, time_ms: int, container_exit_code: int) -> ExecutionResponse:
    """
    根据临时目录中的文件和容器退出码，解析并返回规范化的结果。
    """

    # 定义文件路径
    compile_error_path = os.path.join(temp_dir, "compile_error.txt")
    runtime_error_path = os.path.join(temp_dir, "runtime_error.txt")
    output_path = os.path.join(temp_dir, "output.txt")

    # ----------------------------------------------------
    # 检查 1: 编译错误 (COMPILE_ERROR)
    # ----------------------------------------------------
    compile_error = _read_file_content(compile_error_path)
    if compile_error:
        return ExecutionResponse(
            status="COMPILE_ERROR",
            output="",
            error=compile_error,
            time_ms=0
        )

    # ----------------------------------------------------
    # 检查 2: 运行时错误或成功
    # ----------------------------------------------------

    program_output = _read_file_content(output_path)
    runtime_error = _read_file_content(runtime_error_path)

    # 检查容器内程序（a.out）的退出码
    if container_exit_code == 124:
        # 退出码 124 是容器内 'timeout' 命令的特殊标记
        return ExecutionResponse(
            status="TIMEOUT",
            output=program_output,
            error="Program execution exceeded the time limit (2000ms).",
            time_ms=time_ms
        )
    elif container_exit_code != 0:
        # 非 0 且非 124 的退出码，视为运行时错误
        error_msg = f"Program exited with non-zero status code: {container_exit_code}. {runtime_error}"

        return ExecutionResponse(
            status="RUNTIME_ERROR",
            output=program_output,
            error=error_msg,
            time_ms=time_ms
        )

    # ----------------------------------------------------
    # 检查 3: 成功 (SUCCESS)
    # ----------------------------------------------------
    return ExecutionResponse(
        status="SUCCESS",
        output=program_output,
        error="",
        time_ms=time_ms
    )


def execute_c_code_in_docker(code: str, input_data: str) -> ExecutionResponse:
    """
    核心执行流程：创建文件 -> 调用 Docker SDK -> 解析结果 -> 清理。
    """
    try:
        DOCKER_CLIENT = docker.from_env(timeout=60)
    except Exception as e:
        return ExecutionResponse(
            status="RUNTIME_ERROR",
            output="",
            error=f"Docker client failed to initialize: {e}. Is Docker Desktop running?",
            time_ms=0
        )

    temp_dir = tempfile.mkdtemp()

    temp_dir_abs = os.path.abspath(temp_dir).replace('\\', '/')

    # 将主机临时目录挂载到容器内的 /code
    volume_mounts = {
        temp_dir_abs: {
            'bind': '/code',
            'mode': 'rw'
        }
    }

    # 2. 写入文件
    try:
        with open(os.path.join(temp_dir, "code.c"), "w", encoding='utf-8') as f:
            f.write(code)
        with open(os.path.join(temp_dir, "input.txt"), "w", encoding='utf-8') as f:
            f.write(input_data)

        # 3. 构造容器内的执行命令 (可执行文件放在 /tmp 目录，彻底绕过卷挂载权限问题)
        container_command = (
            # 1. 编译到容器内部的 /tmp 目录
            "gcc -o /tmp/a.out /code/code.c 2> /code/compile_error.txt && "
            # 2. 确保 /tmp/a.out 拥有可执行权限 (即使在 /tmp，也要保险)
            "chmod +x /tmp/a.out && "
            # 3. 运行程序
            f"timeout {TIMEOUT_SECONDS}s /tmp/a.out < /code/input.txt 1> /code/output.txt 2> /code/runtime_error.txt"
        )

        start_time = time.time()

        # 4. 调用 Docker SDK 执行容器
        container = DOCKER_CLIENT.containers.run(
            image=JUDGE_IMAGE,
            command=["/bin/sh", "-c", container_command],
            volumes=volume_mounts,
            detach=True,
            remove=True,

            # 资源限制
            mem_limit=f"{MEMORY_LIMIT_MB}m",
            cpu_quota=100000,
            cpu_period=100000,

            # 移除 network_mode="none"
            tty=False
        )

        # 等待容器完成
        result = container.wait(timeout=TIMEOUT_SECONDS + 2)
        container_exit_code = result.get('StatusCode', 1)

        end_time = time.time()
        time_ms = int((end_time - start_time) * 1000)

        # 6. 解析结果 (文件仍在 /code/ 中，可读)
        return _parse_results(temp_dir, time_ms, container_exit_code)

    except ReadTimeout:
        try:
            container.kill()
        except:
            pass

        time_ms = (TIMEOUT_SECONDS + 2) * 1000
        return ExecutionResponse(
            status="TIMEOUT",
            output="",
            error="Execution handler timed out while waiting for container response.",
            time_ms=time_ms
        )
    except APIError as e:
        return ExecutionResponse(
            status="RUNTIME_ERROR",
            output="",
            error=f"Docker API error: {e}",
            time_ms=0
        )
    except Exception as e:
        return ExecutionResponse(
            status="RUNTIME_ERROR",
            output="",
            error=f"Internal system error: {str(e)}",
            time_ms=0
        )
    finally:
        # 7. 清理
        if os.path.exists(temp_dir):
            shutil.rmtree(temp_dir)
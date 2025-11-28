# c_judge_service/main.py

from fastapi import FastAPI
from models import ExecutionRequest, ExecutionResponse
from judge_core import execute_c_code_in_docker  # <--- 导入核心执行函数

# 创建 FastAPI 实例
app = FastAPI(
    title="C Language Judge/Execution Service",
    description="Backend API for secure C code compilation and execution."
)


@app.post(
    "/api/v1/execute",
    response_model=ExecutionResponse,
    summary="Compile and Run C Code in a Sandbox"
)
async def execute_code(request: ExecutionRequest):
    """
    接收 C 语言代码，在 Docker 沙箱中进行编译和运行，并返回执行结果。
    """

    # 调用核心 Judge 逻辑
    result = execute_c_code_in_docker(
        code=request.code,
        input_data=request.input
    )

    return result


if __name__ == "__main__":
    import uvicorn

    # 启动 Uvicorn 服务器
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
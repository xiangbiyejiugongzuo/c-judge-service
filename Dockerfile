# c_judge_service/Dockerfile
# 使用基于 Debian 的 Python 镜像 (兼容性优于 Alpine)
FROM python:3.11-slim

# 设置工作目录
WORKDIR /app

# 安装 coreutils (提供 timeout 命令) 和 gcc/g++ 编译器
# 核心更改: 使用 apt 而非 apk
RUN apt-get update && apt-get install -y coreutils gcc

# 复制依赖文件并安装
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# 复制应用代码
COPY . .

# 暴露端口
EXPOSE 8000

# 启动服务
CMD ["gunicorn", "main:app", "--workers", "4", "--worker-class", "uvicorn.workers.UvicornWorker", "--bind", "0.0.0.0:8000"]
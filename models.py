# c_judge_service/models.py

from pydantic import BaseModel
from typing import Literal

# 严格限定 status 字段的值
StatusLiteral = Literal["SUCCESS", "COMPILE_ERROR", "RUNTIME_ERROR", "TIMEOUT"]

# -------------------------
# 1. 请求主体 (Request Body) 规范
# -------------------------
class ExecutionRequest(BaseModel):
    """
    接收用户提交的代码和输入数据。
    """
    code: str
    input: str
    # 语言类型，我们只支持 C
    language: Literal["C"] = "C"

# -------------------------
# 2. 响应主体 (Response Body) 规范
# -------------------------
class ExecutionResponse(BaseModel):
    """
    返回代码执行的结果。
    """
    status: StatusLiteral
    output: str
    error: str
    # 程序运行时间（毫秒）
    time_ms: int
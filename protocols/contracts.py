"""
契约定义：所有 Agent 与 Harness 之间的交互都通过确定的 Schema
这是 Harness Engineering 的核心 - 用确定性结构包裹不确定性
"""
from pydantic import BaseModel, Field
from typing import Dict, Any, List, Optional
from enum import Enum

class ToolName(str, Enum):
    """Agent 可用的工具集合 - 每个工具是一个明确的权限边界"""
    READ = "read"
    WRITE = "write"
    BASH = "bash"
    GREP = "grep"
    LS = "ls"
class ToolCall(BaseModel):
    """工具调用的标准格式"""
    tool: ToolName
    args: Dict[str, Any]
    thought: Optional[str] = None  # Agent 的思考过程，用于审计
class FileContent(BaseModel):
    """文件内容的确定性表示"""
    path: str
    content: str
    sha256: Optional[str] = None  # 用于变更追踪
class ExecutionResult(BaseModel):
    """执行结果的统一格式"""
    success: bool
    output: str
    error: Optional[str] = None
    execution_time_ms: float = 0.0
class LintRule(BaseModel):
    """Linter 规则 - 确定性检查的核心"""
    name: str
    pattern: str  # 正则表达式
    action: str  # "REJECT" or "WARN"
    message: str
class ValidationReport(BaseModel):
    """验证报告 - 反馈回路的核心产出"""
    passed: bool
    checks_passed: List[str] = []
    checks_failed: List[Dict[str, str]] = []
    linter_errors: List[str] = []
    test_results: Optional[Dict] = None

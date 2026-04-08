"""
Agent 工具集：每个工具都是一个明确的权限边界
这是 Harness Engineering 的核心 - 不给 Agent 万能工具
"""
import os
import re
from pathlib import Path
from typing import List, Optional
from protocols.contracts import ToolCall, ExecutionResult, FileContent
class ToolRegistry:
    """工具注册表：管理所有 Agent 可用的工具"""
    def __init__(self, workspace_root: str = "."):
        self.workspace_root = Path(workspace_root).resolve()
        self.read_only_paths = [self.workspace_root / "specs"]
    def execute(self, tool_call: ToolCall) -> ExecutionResult:
        """执行工具调用"""
        method = getattr(self, f"_{tool_call.tool.value}", None)
        if method is None:
            return ExecutionResult(
                success=False,
                output="",
                error=f"未知工具: {tool_call.tool}"
            )

        try:
            return method(**tool_call.args)
        except Exception as e:
            return ExecutionResult(
                success=False,
                output="",
                error=str(e)
            )
    def _read(self, path: str) -> ExecutionResult:
        """读取文件 - 只读操作，零副作用"""
        full_path = self._safe_path(path)

        if not full_path.exists():
            return ExecutionResult(
                success=False,
                output="",
                error=f"文件不存在: {path}"
            )
        # 安全检查：只允许读取项目内文件
        if not str(full_path).startswith(str(self.workspace_root)):
            return ExecutionResult(
                success=False,
                output="",
                error=f"安全策略禁止读取项目外文件: {path}"
            )
        try:
            content = full_path.read_text(encoding='utf-8')
            return ExecutionResult(
                success=True,
                output=content,
                error=None
            )
        except Exception as e:
            return ExecutionResult(
                success=False,
                output="",
                error=f"读取文件失败: {e}"
            )
    def _write(self, path: str, content: str) -> ExecutionResult:
        """写入文件 - 需要人类确认的操作"""
        full_path = self._safe_path(path)
        # 安全检查
        if not str(full_path).startswith(str(self.workspace_root)):
            return ExecutionResult(
                success=False,
                output="",
                error=f"安全策略禁止写入项目外文件: {path}"
            )
        # 检查是否在只读目录
        for ro_path in self.read_only_paths:
            if str(full_path).startswith(str(ro_path)):
                return ExecutionResult(
                    success=False,
                    output="",
                    error=f"禁止修改只读目录: {ro_path}"
                )
        try:
            full_path.parent.mkdir(parents=True, exist_ok=True)
            full_path.write_text(content, encoding='utf-8')
            return ExecutionResult(
                success=True,
                output=f"成功写入 {full_path}",
                error=None
            )
        except Exception as e:
            return ExecutionResult(
                success=False,
                output="",
                error=f"写入文件失败: {e}"
            )

    def _ls(self, path: str = ".") -> ExecutionResult:
        """列出目录内容 - 只读操作"""
        full_path = self._safe_path(path)
        if not full_path.exists():
            return ExecutionResult(
                success=False,
                output="",
                error=f"目录不存在: {path}"
            )
        try:
            items = []
            for item in full_path.iterdir():
                item_type = "DIR" if item.is_dir() else "FILE"
                items.append(f"{item_type}: {item.name}")

            output = "\n".join(items)
            return ExecutionResult(
                success=True,
                output=output,
                error=None
            )
        except Exception as e:
            return ExecutionResult(
                success=False,
                output="",
                error=f"列出目录失败: {e}"
            )
    def _grep(self, pattern: str, path: str = ".") -> ExecutionResult:
        """搜索文件内容 - 只读操作，使用确定性的正则表达式"""
        full_path = self._safe_path(path)
        if not full_path.exists():
            return ExecutionResult(
                success=False,
                output="",
                error=f"路径不存在: {path}"
            )
        try:
            matches = []
            regex = re.compile(pattern)

            for file_path in full_path.rglob("*.py"):
                if file_path.is_file():
                    try:
                        content = file_path.read_text(encoding='utf-8')
                        for line_num, line in enumerate(content.split('\n'), 1):
                            if regex.search(line):
                                matches.append(
                                    f"{file_path.relative_to(self.workspace_root)}:{line_num}: {line.strip()}")
                    except:
                        continue

            output = "\n".join(matches[:50])  # 限制输出行数
            return ExecutionResult(
                success=True,
                output=output if output else "未找到匹配项",
                error=None
            )
        except Exception as e:
            return ExecutionResult(
                success=False,
                output="",
                error=f"搜索失败: {e}"
            )
    def _bash(self, command: str) -> ExecutionResult:
        """执行 Bash 命令 - 最高风险工具，最严格限制"""
        # 这里调用沙箱的 bash 执行
        from harness.sandbox import Sandbox
        sandbox = Sandbox()
        return sandbox.execute_bash(command)
    def _safe_path(self, path: str) -> Path:
        """确保路径安全，防止路径遍历攻击"""
        # 1. 统一转为绝对路径（处理掉所有的 .. 和 软链接）
        requested_path = Path(path)
        if not requested_path.is_absolute():
            requested_path = (self.workspace_root / requested_path)
        final_path = requested_path.resolve()
        # 2. 核心检查：final_path 必须是以 workspace_root 开头的
        # is_relative_to 是 Python 3.9+ 的推荐写法
        try:
            final_path.relative_to(self.workspace_root)
        except ValueError:
            # 如果不是以 root 开头，说明它尝试跳出目录了
            raise PermissionError(f"安全警告：禁止访问工作区外路径 {path}")
        return final_path


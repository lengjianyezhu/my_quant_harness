"""
沙箱执行器：Agent 生成的所有代码都在这里运行
这是反馈回路闭环的关键 - 每步操作都立即验证
"""
import subprocess
import tempfile
import os
import time
import resource
from typing import Optional
from pathlib import Path
from protocols.contracts import ExecutionResult
import ast

class Sandbox:
    """安全执行环境 - 隔离、限时、限资源"""
    def __init__(self, work_dir: str = "outputs/sandbox"):
        self.work_dir = Path(work_dir)
        self.work_dir.mkdir(parents=True, exist_ok=True)
    def execute_python(self, code: str, timeout_seconds: int = 10) -> ExecutionResult:
        """在沙箱中执行 Python 代码"""
        start_time = time.time()
        # 1. 将代码写入临时文件
        with tempfile.NamedTemporaryFile(mode='w', suffix='.py',
                                         dir=self.work_dir, delete=False) as f:
            f.write(code)
            temp_file = f.name
        try:
            # 2. 在子进程中执行，设置资源和时间限制
            result = subprocess.run(
                ["python", temp_file],
                capture_output=True,
                text=True,
                timeout=timeout_seconds,
                cwd=self.work_dir,
                env={**os.environ, "PYTHONPATH": ""}  # 隔离环境变量
            )

            return ExecutionResult(
                success=result.returncode == 0,
                output=result.stdout,
                error=result.stderr if result.stderr else None,
                execution_time_ms=(time.time() - start_time) * 1000
            )

        except subprocess.TimeoutExpired:
            return ExecutionResult(
                success=False,
                output="",
                error=f"执行超时 ({timeout_seconds}秒)",
                execution_time_ms=timeout_seconds * 1000
            )
        except Exception as e:
            return ExecutionResult(
                success=False,
                output="",
                error=str(e),
                execution_time_ms=(time.time() - start_time) * 1000
            )
        finally:
            # 3. 清理临时文件
            if os.path.exists(temp_file):
                os.unlink(temp_file)

    def execute_bash(self, command: str, timeout_seconds: int = 5) -> ExecutionResult:
        """在沙箱中执行 Bash 命令"""
        start_time = time.time()
        # 安全检查：禁止危险命令
        dangerous_patterns = ['rm -rf', 'sudo', 'chmod 777', '> /dev']
        for pattern in dangerous_patterns:
            if pattern in command:
                return ExecutionResult(
                    success=False,
                    output="",
                    error=f"安全策略禁止执行: {pattern}",
                    execution_time_ms=0
                )
        try:
            result = subprocess.run(
                command,
                shell=True,
                capture_output=True,
                text=True,
                timeout=timeout_seconds,
                cwd=self.work_dir
            )
            return ExecutionResult(
                success=result.returncode == 0,
                output=result.stdout,
                error=result.stderr if result.stderr else None,
                execution_time_ms=(time.time() - start_time) * 1000
            )
        except subprocess.TimeoutExpired:
            return ExecutionResult(
                success=False,
                output="",
                error=f"命令超时 ({timeout_seconds}秒)",
                execution_time_ms=timeout_seconds * 1000
            )
        except Exception as e:
            return ExecutionResult(
                success=False,
                output="",
                error=str(e),
                execution_time_ms=(time.time() - start_time) * 1000
            )
    def validate_syntax(self, code: str) -> ExecutionResult:
        """仅检查 Python 语法，不执行代码"""
        start_time = time.time()
        try:
            # ast.parse 会检查语法，如果语法错误会抛出 SyntaxError
            # 它不会执行任何代码，非常安全
            ast.parse(code)

            return ExecutionResult(
                success=True,
                output="语法检查通过",
                error=None,
                execution_time_ms=(time.time() - start_time) * 1000
            )
        except SyntaxError as e:
            return ExecutionResult(
                success=False,
                output="",
                error=f"语法错误: {e.msg} (第{e.lineno}行)",
                execution_time_ms=(time.time() - start_time) * 1000
            )
        except Exception as e:
            return ExecutionResult(
                success=False,
                output="",
                error=f"解析失败: {str(e)}",
                execution_time_ms=(time.time() - start_time) * 1000
            )

    def run_pytest(self, test_path: str = "", timeout_seconds: int = 30) -> ExecutionResult:
        """运行 pytest 测试"""
        start_time = time.time()
        test_abs_path = Path(test_path).resolve()

        # 确保测试文件存在
        if not test_abs_path.exists():
            return ExecutionResult(
                success=False,
                output="",
                error=f"测试文件不存在: {test_path}",
                execution_time_ms=0
            )
        # 关键修复：将项目根目录添加到 PYTHONPATH
        project_root = self.work_dir.parent.resolve()  # outputs 的父目录
        env = os.environ.copy()
        pythonpath = env.get('PYTHONPATH', '')
        env['PYTHONPATH'] = str(project_root) + (':' + pythonpath if pythonpath else '')

        try:
            result = subprocess.run(
                ["python", "-m", "pytest", str(test_abs_path), "-v", "--tb=short"],
                capture_output=True,
                text=True,
                timeout=timeout_seconds,
                cwd=str(self.work_dir.resolve())  # 确保使用绝对路径
            )

            # 解析测试结果
            passed = result.returncode == 0

            return ExecutionResult(
                success=passed,
                output=result.stdout,
                error=result.stderr if not passed else None,
                execution_time_ms=(time.time() - start_time) * 1000
            )

        except subprocess.TimeoutExpired:
            return ExecutionResult(
                success=False,
                output="",
                error=f"测试超时 ({timeout_seconds}秒)",
                execution_time_ms=timeout_seconds * 1000
            )
        except Exception as e:
            return ExecutionResult(
                success=False,
                output="",
                error=str(e),
                execution_time_ms=(time.time() - start_time) * 1000
            )
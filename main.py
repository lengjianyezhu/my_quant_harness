"""
主入口 v2.0：集成自愈循环
用户需求 → Agent生成代码 → Linter → 语法检查 → 测试 → 失败 → 自动修复 → 重新验证
"""
import os
from dotenv import load_dotenv
from pathlib import Path
from openai import OpenAI

from harness.sandbox import Sandbox
from harness.tools import ToolRegistry
from harness.linter import DeterministicLinter
from harness.test_generator import TestGenerator
from harness.self_healer import SelfHealer
from protocols.contracts import ToolCall, ToolName, ValidationReport

# 加载环境变量
load_dotenv()
class Agent:
    """极简 Agent - 只负责调用 LLM 和解析响应"""

    def __init__(self):
        self.client = OpenAI(
            api_key=os.getenv("DEEPSEEK_API_KEY"),
            base_url=os.getenv("DEEPSEEK_BASE_URL"),

        )
        self.model = os.getenv('AI_MODEL')

    def generate_code(self, user_request: str, context: str = "") -> str:
        """生成代码 - 这是唯一不确定的部分"""
        system_prompt = """你是一个 Python 代码生成器。
                            只输出代码，不要有任何解释。
                            代码必须包含完整的函数定义和 docstring。
                            使用类型注解。
                            包含适当的错误处理（try/except）。
                            **可以导入任何 Python 标准库（如 math, numpy, pandas, typing 等）。**
                            如果需要数学计算，请导入 math 或使用 numpy。
                        """
        user_prompt = f"""
                项目规范：
                {context}
        
                用户需求：{user_request}
                请生成完整的 Python 代码：
                """
        response = self.client.chat.completions.create(
            model=self.model,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt}
            ],
            temperature=0.1,  # 低温提高确定性
        )

        code = response.choices[0].message.content
        code = self._clean_code(code)
        return code
    def _clean_code(self, raw_code: str) -> str:
        """安全地清理代码格式，不会截断内容"""
        code = raw_code.strip()

        # 处理只有开标记没有闭标记的情况
        if code.startswith("```python"):
            code = code[9:]  # 移除 ```python
            # 如果后面还有 ```，移除它
            if code.endswith("```"):
                code = code[:-3]
        elif code.startswith("```"):
            code = code[3:]
            if code.endswith("```"):
                code = code[:-3]

        # 额外检查：如果清理后变短了很多，说明有问题，返回原始代码
        if len(code) < len(raw_code) * 0.5 and len(raw_code) > 100:
            print(f"警告：代码清理可能异常，使用原始版本")
            return raw_code.strip()

        return code.strip()


def validate_full(
        code: str,
        code_path: str,
        sandbox: Sandbox,
        linter: DeterministicLinter,
        test_gen: TestGenerator
) -> ValidationReport:
    """完整的验证流程"""

    report = ValidationReport(passed=True)

    # 1. Linter 检查（只检查类型注解等，不阻断）
    lint_report = linter.lint_code(code, code_path)
    report.linter_errors = lint_report.linter_errors
    report.checks_failed = lint_report.checks_failed

    # 类型注解缺失只是警告，不阻断
    # 除非有 REJECT 级别的错误

    # 2. 语法检查（必须通过）
    syntax_result = sandbox.validate_syntax(code)
    if not syntax_result.success:
        report.passed = False
        report.linter_errors.append(f"语法错误: {syntax_result.error}")
        return report

    # 3. 生成并运行测试
    try:
        # 确保代码文件已经保存
        code_abs_path = Path(code_path).resolve()
        if not code_abs_path.exists():
            report.passed = False
            report.linter_errors.append(f"代码文件不存在: {code_path}")
            return report

        # 生成测试文件
        test_path = test_gen.save_tests(code, str(code_abs_path))

        # 调试：打印路径信息
        print(f"  代码文件: {code_abs_path}")
        print(f"  测试文件: {test_path.resolve()}")
        print(f"  测试文件存在: {test_path.exists()}")

        # 运行测试
        test_result = sandbox.run_pytest(str(test_path))

        report.test_results = {
            "passed": test_result.success,
            "output": test_result.output,
            "errors": test_result.error
        }

        # 只有测试通过才算整体通过
        if not test_result.success:
            report.passed = False

    except Exception as e:
        report.passed = False
        report.linter_errors.append(f"测试执行失败: {str(e)}")

    return report
def main():
    print("=" * 70)
    print("My Quant Harness v2.0 - 自愈循环已启用")
    print("=" * 70)
    print("\n核心理念：生成 → 验证 → 失败 → 修复 → 再验证")
    print("-" * 70)

    # 1. 初始化 Harness 组件
    sandbox = Sandbox()
    linter = DeterministicLinter()
    tools = ToolRegistry()
    agent = Agent()
    test_gen = TestGenerator()
    healer = SelfHealer(
        api_key=os.getenv("DEEPSEEK_API_KEY"),
        base_url=os.getenv("DEEPSEEK_BASE_URL"),
        model = os.getenv("AI_MODEL"),
        max_attempts=3
    )

    # 2. 读取项目规范（Repo as System of Record）
    specs_dir = Path("specs")
    agent_context = ""
    if (specs_dir / "AGENTS.md").exists():
        agent_context = (specs_dir / "AGENTS.md").read_text()
        print("\n✓ 已加载 AGENTS.md（项目地图）")
    # 3. 用户输入
    print("\n请输入你的需求：")
    user_request = input("> ")
    if not user_request:
        user_request = "实现一个计算两个数之和的函数，包含错误处理"
    print(f"\n[Agent] 初始生成: {user_request}")
    # 4. Agent 生成代码（不确定性区域）
    current_code = agent.generate_code(user_request, agent_context)
    print(f"生成的代码：{current_code}")
    # 5. 保存代码（写入工具）
    output_path = "outputs/generated/generated_code.py"

    # 自愈循环 - 清晰的逻辑
    MAX_ATTEMPTS = 3
    success = False

    for attempt in range(1, MAX_ATTEMPTS + 1):
        print(f"\n{'=' * 50}")
        print(f"尝试 {attempt}/{MAX_ATTEMPTS}")
        print(f"{'=' * 50}")

        # 1. 保存当前代码
        tools.execute(ToolCall(
            tool=ToolName.WRITE,
            args={"path": output_path, "content": current_code}
        ))

        # 2. 完整验证
        print("\n[验证] 运行 Linter + 语法检查 + 测试...")
        report = validate_full(current_code, output_path, sandbox, linter, test_gen)
        print(report)
        # 3. 显示结果
        if report.linter_errors:
            print(f"\n❌ 发现 {len(report.linter_errors)} 个错误")
            for err in report.linter_errors[:3]:
                print(f"  - {err}")

        # 4. 判断是否通过
        if report.passed:
            print("\n" + "=" * 70)
            print("🎉 成功！所有验证通过！")
            print("=" * 70)
            success = True
            break

        # 5. 未通过，尝试修复（最后一次不再修复）
        if attempt < MAX_ATTEMPTS:
            print(f"\n[SelfHealer] 尝试修复代码...")
            fixed_code = healer.heal(
                current_code, report, user_request, agent_context
            )
            print(f"fixed_code:\n {fixed_code}")
            # 检查是否产生了有效修复
            if fixed_code and fixed_code != current_code and len(fixed_code) > 50:
                current_code = fixed_code

                print("✓ 代码已修复，进入下一轮验证")
            else:
                print("❌ 自愈未能产生有效修复，停止尝试")
                break
        else:
            print(f"\n❌ 达到最大尝试次数 ({MAX_ATTEMPTS})，请手动检查")

    if success:
        print(f"\n最终代码: {output_path}")
    else:
        print(f"\n失败，最后的代码保存在: {output_path}")


if __name__ == "__main__":
    main()



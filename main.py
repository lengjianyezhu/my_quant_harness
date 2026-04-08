"""
主入口：演示 Harness Engineering 的最小闭环
用户输入需求 -> Agent 生成代码 -> 沙箱执行 -> Linter 检查 -> 反馈
"""
import os
from dotenv import load_dotenv
from pathlib import Path
from openai import OpenAI

from harness.sandbox import Sandbox
from harness.tools import ToolRegistry
from harness.linter import DeterministicLinter
from protocols.contracts import ToolCall, ToolName

# 加载环境变量
load_dotenv()
class MinimalAgent:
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
        # 清理可能的 markdown 标记
        if code.startswith("```python"):
            code = code[9:]
        if code.startswith("```"):
            code = code[3:]
        if code.endswith("```"):
            code = code[:-3]
        return code.strip()
def main():
    print("=" * 60)
    print("My Quant Harness - Harness Engineering Demo")
    print("=" * 60)
    print("\n核心理念：模型是引擎，Harness 是整车")
    print("反馈回路：代码生成 → Linter → 语法检查 → 结果")
    print("-" * 60)

    # 1. 初始化 Harness 组件
    sandbox = Sandbox()
    linter = DeterministicLinter()
    tools = ToolRegistry()
    agent = MinimalAgent()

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
    print(f"\n[Agent] 正在处理: {user_request}")
    # 4. Agent 生成代码（不确定性区域）
    generated_code = agent.generate_code(user_request, agent_context)
    print("\n[Agent] 生成的代码：")
    print("-" * 40)
    print(generated_code)
    print("-" * 40)
    # 5. 保存代码（写入工具）
    output_path = "outputs/generated/generated_code.py"
    result = tools.execute(ToolCall(
        tool=ToolName.WRITE,
        args={"path": output_path, "content": generated_code}
    ))
    if not result.success:
        print(f"\n❌ 写入失败: {result.error}")
        return
    print(f"\n✓ 代码已保存到 {output_path}")
    # 6. Linter 检查（确定性验证）
    print("\n[Linter] 正在检查代码规范...")
    lint_report = linter.lint_code(generated_code, output_path)

    if lint_report.linter_errors:
        print("❌ Linter 发现错误（REJECT级别）：")
        for err in lint_report.linter_errors:
            print(f"  - {err}")
    else:
        print("✓ Linter REJECT级别检查通过")
    if lint_report.checks_failed:
        print("⚠️ Linter 警告：")
        for warn in lint_report.checks_failed:
            print(f"  - 行{warn['line']}: {warn['message']}")

    # 7. 语法检查（沙箱执行）
    print("\n[Sandbox] 正在检查语法...")
    syntax_result = sandbox.validate_syntax(generated_code)
    if syntax_result.success:
        print("✓ 语法检查通过")
    else:
        print(f"❌ 语法错误:\n{syntax_result.error}")
    # 8. 最终报告
    print("\n" + "=" * 60)
    print("执行报告")
    print("=" * 60)

    all_passed = (
            syntax_result.success and
            len(lint_report.linter_errors) == 0
    )

    if all_passed:
        print("\n✅ 成功！代码已通过所有确定性验证。")
        print("\n下一步：可以运行 python -m pytest 添加单元测试")
    else:
        print("\n❌ 验证失败，请根据上述错误修复代码。")
        print("\n反馈回路：错误信息 → Agent → 重新生成")

    print(f"\n执行时间: {syntax_result.execution_time_ms:.0f}ms")


if __name__ == "__main__":
    main()


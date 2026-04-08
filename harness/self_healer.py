"""
自愈引擎：当验证失败时，自动让 Agent 修复代码
这是 Harness Engineering 的核心反馈回路
"""

import time
from typing import List, Dict, Any, Optional
from pathlib import Path
from openai import OpenAI
from protocols.contracts import ValidationReport

class SelfHealer:
    """自愈引擎 - 自动修复失败的代码"""
    def __init__(self, api_key: str, base_url: str, max_attempts: int = 3,model:str = 'deepseek-chat'):
        self.client = OpenAI(api_key=api_key, base_url=base_url)
        self.model = model
        self.max_attempts = max_attempts

    def heal(self, original_code: str, error_report: ValidationReport,
             user_request: str, context: str = "") -> Optional[str]:
        """
            尝试修复代码

            Returns:
                修复后的代码，如果无法修复则返回 None
        """
        print(f"\n[SelfHealer] 启动自愈循环 (最多 {self.max_attempts} 次)")
        current_code = original_code
        attempt = 0
        while attempt < self.max_attempts:
            attempt += 1
            print(f"\n--- 自愈尝试 {attempt}/{self.max_attempts} ---")
            # 构建修复提示
            fix_prompt = self._build_fix_prompt(
                current_code, error_report, user_request, context
            )
            # 调用 LLM 修复
            fixed_code = self._call_fixer(fix_prompt)
            if not fixed_code:
                print("❌ 修复失败：LLM 返回空结果")
                continue
            # 返回修复后的代码（外层会重新验证）
            current_code = fixed_code
            # 如果这是最后一次尝试，返回结果
            if attempt == self.max_attempts:
                print(f"⚠️ 达到最大尝试次数 ({self.max_attempts})")
                return current_code
            # 否则让外层重新验证，这里只负责生成修复版本
            # 注意：实际的验证在循环外进行
            break
        return current_code
    def _build_fix_prompt(self, code: str, error_report: ValidationReport,
                          user_request: str, context: str) -> str:
        """构建修复提示"""
        # 收集错误信息
        errors = []

        if error_report.linter_errors:
            errors.append("【Linter 错误（必须修复）】")
            errors.extend(error_report.linter_errors)

        if error_report.checks_failed:
            errors.append("【Linter 警告（建议修复）】")
            for warn in error_report.checks_failed:
                errors.append(f"  行{warn['line']}: {warn['message']}")

        if error_report.test_results and not error_report.test_results.get('passed', True):
            errors.append("【测试失败】")
            errors.append(str(error_report.test_results.get('errors', [])))

        error_text = '\n'.join(errors)

        prompt = f"""
                    ## 任务
                    修复以下代码中的错误。
                    
                    ## 原始需求
                    {user_request}
                    
                    ## 项目规范
                    {context}
                    
                    ## 当前代码
                    ```python
                    {code}
                    
                    ## 错误信息
                    {error_text}
                    
                    ## 修复要求
                        1.保持函数签名不变（除非修复需要）
                        2.添加完整的 docstring
                        3.使用类型注解
                        4.修复所有 Linter 错误
                        5.只输出修复后的代码，不要有任何解释
                        6.不要使用 markdown 代码块标记
                    ## 修复后的代码
                   """
        return prompt

    def _call_fixer(self, prompt: str) -> Optional[str]:
        """调用 LLM 修复代码"""
        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": "你是一个 Python 代码修复专家。只输出修复后的代码，不要有任何解释。"},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.1,  # 低温提高确定性
            )
            code = response.choices[0].message.content
            # 安全清理：只移除包裹的markdown，不截断内容
            if code.startswith("```python") and code.endswith("```"):
                code = code[9:-3]
            elif code.startswith("```") and code.endswith("```"):
                code = code[3:-3]

            # 验证清理后的代码是否合理
            if len(code) < 20 and len(response.choices[0].message.content) > 50:
                # 清理异常，返回原始内容
                return response.choices[0].message.content.strip()

            return code.strip()

        except Exception as e:
            print(f"修复调用失败: {e}")
            return None



                    


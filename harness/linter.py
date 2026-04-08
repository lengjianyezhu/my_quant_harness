"""
Linter：将架构约束编码为机器可执行的规则
这是 Harness Engineering 的核心 - 不靠 code review 口头传达
"""

import re
import yaml
from pathlib import Path
from typing import List, Dict
from protocols.contracts import LintRule, ValidationReport
class DeterministicLinter:
    """确定性 Linter - 不依赖 LLM，纯规则引擎"""
    def __init__(self, constraints_path: str = "specs/CONSTRAINTS.yaml"):
        self.constraints_path = Path(constraints_path)
        self.rules = self._load_rules()
    def _load_rules(self) -> List[LintRule]:
        """从 YAML 文件加载规则"""
        if not self.constraints_path.exists():
            # 返回默认规则
            return [
                LintRule(
                    name="no_print",
                    pattern=r"print\(",
                    action="WARN",
                    message="生产代码中不应使用 print()，请使用 logging"
                ),
                LintRule(
                    name="no_eval",
                    pattern=r"\beval\(",
                    action="REJECT",
                    message="禁止使用 eval()，存在安全风险"
                ),
                LintRule(
                    name="function_docstring",
                    pattern=r"def \w+\([^)]*\):\s*\n\s*\"\"\"",
                    action="WARN",
                    message="函数缺少 docstring"
                ),
            ]
        with open(self.constraints_path, 'r') as f:
            config = yaml.safe_load(f)

        rules = []
        for rule_config in config.get('rules', []):
            rules.append(LintRule(
                name=rule_config['name'],
                pattern=rule_config['pattern'],
                action=rule_config.get('action', 'WARN'),
                message=rule_config.get('message', '')
            ))

        return rules
    def lint_code(self, code: str, filename: str = "<string>") -> ValidationReport:
        """检查代码是否符合规则"""
        report = ValidationReport(passed=True)
        lines = code.split('\n')
        for rule in self.rules:
            regex = re.compile(rule.pattern)

            for line_num, line in enumerate(lines, 1):
                if regex.search(line):
                    error_msg = f"{filename}:{line_num}: {rule.message} [{rule.name}]"

                    if rule.action == "REJECT":
                        report.passed = False
                        report.linter_errors.append(error_msg)
                    else:
                        report.checks_failed.append({
                            "line": line_num,
                            "message": error_msg
                        })

        return report

    def lint_file(self, filepath: Path) -> ValidationReport:
        """检查文件是否符合规则"""
        try:
            content = filepath.read_text(encoding='utf-8')
            return self.lint_code(content, str(filepath))
        except Exception as e:
            return ValidationReport(
                passed=False,
                linter_errors=[f"无法读取文件 {filepath}: {e}"]
            )









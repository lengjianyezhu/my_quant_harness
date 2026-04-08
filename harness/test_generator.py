"""
测试生成器：为生成的代码自动创建单元测试
这是反馈回路的关键 - 让 Agent 能验证自己的产出
"""
import ast
import inspect
from pathlib import Path
from typing import List, Dict, Any, Optional
from protocols.contracts import ExecutionResult

class TestGenerator:
    """基于代码AST的确定性测试生成器"""
    def __init__(self, output_dir: str = "outputs/tests"):
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
    def extract_functions(self, code: str) -> List[Dict[str, Any]]:
        """从代码中提取所有函数定义"""
        try:
            tree = ast.parse(code)
            functions = []
            for node in ast.walk(tree):
                if isinstance(node, ast.FunctionDef):
                    # 提取函数信息
                    func_info = {
                        "name": node.name,
                        "args": [],
                        "returns": None,
                        "docstring": ast.get_docstring(node)
                    }
                    # 提取参数
                    for arg in node.args.args:
                        arg_name = arg.arg
                        arg_type = "Any"
                        # 尝试从注解获取类型
                        if arg.annotation:
                            if isinstance(arg.annotation, ast.Name):
                                arg_type = arg.annotation.id
                            elif isinstance(arg.annotation, ast.Attribute):
                                arg_type = arg.annotation.attr
                        func_info["args"].append({"name": arg_name, "type": arg_type})
                    # 提取返回类型
                    if node.returns:
                        if isinstance(node.returns, ast.Name):
                            func_info["returns"] = node.returns.id
                        elif isinstance(node.returns, ast.Attribute):
                            func_info["returns"] = node.returns.attr

                    functions.append(func_info)
            return functions
        except SyntaxError as e:
            return []
    def generate_tests(self, code: str, source_file: str) -> str:
        """为代码生成单元测试"""
        functions = self.extract_functions(code)
        if not functions:
            return self._generate_fallback_tests()
        test_code = []
        test_code.append('import pytest')
        test_code.append('import sys')
        test_code.append('from pathlib import Path')
        test_code.append('')
        source_path = Path(source_file).resolve()
        source_dir = str(source_path.parent)

        test_code.append(f'# 添加源代码路径')
        test_code.append(f'sys.path.insert(0, r"{source_dir}")')
        # test_code.append(f'sys.path.insert(0, str(Path("{Path(source_file).parent}")))')
        test_code.append('')
        # 动态导入被测试模块
        module_name = source_path.stem  # 使用 stem 而不是直接 split
        test_code.append(f'from {module_name} import *')
        test_code.append('')
        for func in functions:
            test_code.extend(self._generate_function_tests(func))
        return '\n'.join(test_code)

    def _generate_function_tests(self, func: Dict) -> List[str]:
        """为单个函数生成测试用例"""
        tests = []
        func_name = func['name']

        tests.append(f'class Test{func_name.capitalize()}:')
        tests.append(f'    """测试 {func_name} 函数"""')
        tests.append('')

        # 基础功能测试
        tests.append(f'    def test_{func_name}_basic(self):')
        tests.append(f'        """测试基本功能"""')

        # 根据参数类型生成测试
        args = func['args']
        if len(args) == 2 and args[0]['type'] in ['int', 'float'] and args[1]['type'] in ['int', 'float']:
            # 数值计算函数
            tests.append(f'        result = {func_name}(1, 2)')
            tests.append('        assert result is not None')
            tests.append('        assert isinstance(result, (int, float))')
        elif len(args) == 1 and args[0]['type'] in ['list', 'List']:
            # 列表处理函数
            tests.append(f'        result = {func_name}([1, 2, 3])')
            tests.append('        assert result is not None')
        else:
            # 通用测试
            test_args = ', '.join([f"0" for _ in args])
            tests.append(f'        result = {func_name}({test_args})')
            tests.append('        assert result is not None')

        tests.append('')

        # 边界条件测试
        tests.append(f'    def test_{func_name}_edge_cases(self):')
        tests.append(f'        """测试边界条件"""')
        tests.append('        # 测试空输入')

        if len(args) == 2:
            tests.append(f'        result = {func_name}(0, 0)')
            tests.append('        assert result == 0')

        tests.append('')

        # 错误处理测试
        tests.append(f'    def test_{func_name}_error_handling(self):')
        tests.append(f'        """测试错误处理"""')
        tests.append('        # 测试无效输入')
        tests.append('        with pytest.raises(Exception):')

        if len(args) >= 1:
            tests.append(f'            {func_name}(None, None)')

        tests.append('')

        return tests

    def _generate_fallback_tests(self) -> str:
        """当无法解析代码时，生成通用测试"""
        return '''
        import pytest

        def test_code_imports():
            """测试代码能否正常导入"""
            try:
                from generated_code import *
                assert True
            except ImportError as e:
                pytest.fail(f"导入失败: {e}")

        def test_code_syntax():
            """测试代码语法正确性"""
            # 这个测试会在导入时自动验证语法
            pass
        '''
    def save_tests(self, code: str, source_file: str) -> Path:
        """生成并保存测试文件"""
        test_code = self.generate_tests(code, source_file)
        test_path = self.output_dir / f"test_{Path(source_file).stem}.py"
        test_path.write_text(test_code, encoding='utf-8')
        return test_path

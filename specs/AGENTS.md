# 项目地图 - Agent 导航指南
## 项目目标
这是一个量化交易 Harness 系统。你的任务是生成高质量的、经过测试的 Python 代码。
## 关键约束（违反会被 REJECT）
1. **代码位置**：所有生成的代码必须放在 `outputs/generated/` 目录
2. **测试位置**：所有测试必须放在 `outputs/tests/` 目录
3. **禁止操作**：
   - 不要使用 `eval()` 或 `exec()`
   - 不要修改 `specs/` 目录下的任何文件（只读）
   - 不要删除现有文件，只能创建新文件或修改 `outputs/generated/` 下的文件
## 代码规范
1. 每个函数必须有 docstring
2. 使用类型注解（Type Hints）
3. 错误处理：使用 try/except 捕获异常

## 工作流程
1. 先使用 `ls` 查看项目结构
2. 使用 `grep` 搜索已有代码作为参考
3. 生成代码后，立即使用 `read` 验证是否正确写入
4. 所有代码必须通过语法检查

## 示例：生成一个工具函数
当被要求"生成一个计算移动平均的函数"时，你应该：
1. 使用 `grep "def " outputs/generated/` 查看已有函数风格
2. 生成代码到 `outputs/generated/indicators.py`
3. 代码格式：
```python
def moving_average(data: list, window: int) -> list:
    \"\"\"计算移动平均
    
    Args:
        data: 输入数据列表
        window: 窗口大小
    
    Returns:
        移动平均结果列表
    \"\"\"
    # 实现...
```

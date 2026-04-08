# My Quant Harness

基于 Harness Engineering 理念构建的量化交易 Agent 系统。

## 核心理念

- **模型是引擎，Harness 是整车**
- **Repo as System of Record**：所有规则、约束、规范都在代码库中
- **反馈回路闭合**：测试、Linter、沙箱执行构成即时反馈

## 项目结构
```text
my_quant_harness/
├── harness/ # Harness 核心组件
│ ├── sandbox.py # 安全执行环境
│ ├── tools.py # Agent 可用工具
│ ├── state.py # 状态管理
│ └── linter.py # 确定性规则检查器
├── specs/ # 规范文件（Agent 的“地图”）
│ ├── AGENTS.md # 给 Agent 看的项目地图
│ ├── CONSTRAINTS.yaml # 机器可读的约束规则
│ └── TESTING.md # 测试规范
├── agents/ # Agent 实现（轻量级）
│ └── executor.py # 主执行 Agent
├── protocols/ # 通信协议和契约
│ └── contracts.py # Pydantic 模型
├── outputs/ # 产出物（不提交）
└── main.py # 主入口
└── .env.example # 环境变量
```
## 快速开始

``` bash
pip install -r requirements.txt
cp .env.example .env  # 填入你的 API Key
python main.py
```


# investment 项目指南

本文件用于 `investment/` 子目录的默认协作规范。全局规则继承自上级 [../AGENTS.md](../AGENTS.md)。

## 项目范围
- 项目目标、功能优先级与验收标准以 [PRD.md](PRD.md) 为准。
- 交易策略规则以 [投资技巧.md](投资技巧.md) 为准。
- 仅面向 A 股技术分析场景；不包含实时行情、多用户系统、移动端 App、自动实盘交易（见 PRD 的 Not in Scope）。

## 当前阶段与执行顺序
- 当前状态：需求文档已建立（阶段 1 基本完成）。
- 在 `architecture.md` 未建立前，不进入大规模编码。
- 建议顺序：补齐架构与边界 → 建立 `spec/` 与质量门禁 → 再做按切片实现。

## 技术基线（来自 PRD）
- 后端：Python + FastAPI
- 前端：Vue 3 + Element Plus
- 数据库：SQLite
- 定时任务：APScheduler
- 数据源：AKShare（主）/ Tushare（备）

## 构建与测试
- 当前已建立后端最小脚手架（`backend/`、`tests/`、`requirements.txt`）。
- 安装依赖：`python -m pip install -r requirements.txt`
- 运行测试：`python -m pytest -vv tests/test_data_models.py`
- 启动服务：`python -m uvicorn backend.main:app --reload --port 8080`

## 子项目约定（仅补充差异）
- 所有筛选逻辑必须可回测、可复现；涉及指标需给出验证口径。
- 图形识别能力必须有样本集与准确率目标，且在变更时同步更新验收标准。
- 涉及凭证（如数据源 Token、邮件密钥）必须放服务端配置，不得出现在前端或仓库明文。
- 任何策略规则变更必须同时更新 [PRD.md](PRD.md) 与 [投资技巧.md](投资技巧.md) 的对应条目。

## 文档更新规则
- 需求变更：更新 [PRD.md](PRD.md)
- 策略变更：更新 [投资技巧.md](投资技巧.md)
- 架构变更：新增/更新 `architecture.md`
- 迭代状态：新增/更新 `spec/`（按全局规范）

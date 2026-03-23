# investment 项目指南

本文件用于 `investment/` 子目录的默认协作规范。全局规则继承自上级 [../AGENTS.md](../AGENTS.md)。

## 项目范围
- 项目目标、功能优先级与验收标准以 [docs/PRD.md](docs/PRD.md) 为准。
- 交易策略规则以 [docs/投资技巧.md](docs/投资技巧.md) 为准。
- 仅面向 A 股技术分析场景；不包含实时行情、多用户系统、移动端 App、自动实盘交易（见 PRD 的 Not in Scope）。

## 当前阶段与执行顺序
- 当前状态：阶段 4（按最小切片持续迭代），已完成回测报告指标扩展与数据源切换闭环。
- `docs/architecture.md` 与 `docs/spec/` 已建立，后续开发必须先更新切片状态再扩展功能。
- 建议顺序：选定单一切片 → 明确验收与测试 → 开发实现 → 回归验证 → 同步文档状态。

## 技术基线（来自 PRD）
- 后端：Python + FastAPI
- 前端：Vue 3 + Element Plus
- 数据库：SQLite
- 定时任务：APScheduler
- 数据源：AKShare（主）/ Tushare（备）

## 构建与测试
- 安装依赖：`python -m pip install -r requirements.txt`
- 后端全量测试：`PYTHONPATH=investment/src pytest -q investment/src/tests`（Windows 可用 `$env:PYTHONPATH='D:/AI/workspace/Product/investment/src'`）
- 前端构建验证：`cd src/frontend && npm run build`
- 启动服务：`PYTHONPATH=src python -m uvicorn backend.main:app --reload --port 8080`

## 子项目约定（仅补充差异）
- 所有筛选逻辑必须可回测、可复现；涉及指标需给出验证口径。
- 图形识别能力必须有样本集与准确率目标，且在变更时同步更新验收标准。
- 涉及凭证（如数据源 Token、邮件密钥）必须放服务端配置，不得出现在前端或仓库明文。
- 任何策略规则变更必须同时更新 [docs/PRD.md](docs/PRD.md) 与 [docs/投资技巧.md](docs/投资技巧.md) 的对应条目。

## 文档更新规则
- 需求变更：更新 [docs/PRD.md](docs/PRD.md)
- 策略变更：更新 [docs/投资技巧.md](docs/投资技巧.md)
- 架构变更：新增/更新 `docs/architecture.md`
- 迭代状态：新增/更新 `docs/spec/`（按全局规范）

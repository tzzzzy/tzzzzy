# architecture.md（investment）

## 1. 范围与边界
- 产品范围：A 股技术分析场景下的筛选、通知、模拟交易、回测与可视化。
- 非目标：实盘自动交易、多用户系统、移动端 App、实时盘中策略。
- 当前阶段：阶段 4（按最小切片迭代）。

## 2. 技术栈
- 后端：Python + FastAPI + SQLAlchemy
- 前端：Vue3 + Vite + TypeScript + ECharts
- 数据库：SQLite
- 调度：APScheduler
- 数据源：AKShare（主），Tushare（预留）

## 3. 模块划分
- `src/backend/screener/`：筛选引擎与结果持久化。
- `src/backend/notifier/`：通知文案组装与多渠道分发。
- `src/backend/trader/`：模拟交易账户、持仓、买卖规则。
- `src/backend/backtest/`：回测执行、历史任务、权益快照、收益曲线与报告指标。
- `src/backend/scheduler/`：定时任务与运行状态管理。
- `src/frontend/src/App.vue`：MVP 单页聚合交互（后续可拆分页面与组件）。

## 4. 数据模型（核心）
- `ScreeningTask` / `ScreeningResult`：筛选任务及命中明细。
- `PaperAccount` / `PaperPosition` / `PaperTrade`：模拟交易账本。
- `BacktestTask` / `BacktestSnapshot`：回测任务与每日权益快照。

## 5. API 分层
- 控制器层：`src/backend/main.py`（请求校验、响应模型、错误码）。
- 领域服务层：`src/backend/*/service.py`（业务规则与聚合计算）。
- 存储层：SQLAlchemy ORM + Session。

## 6. 关键约束
- 输入校验：回测参数必须满足日期区间合法且初始资金 > 0。
- 安全边界：密钥仅服务端读取（环境变量），不下沉前端。
- 可验证性：所有新增能力必须有自动化测试覆盖关键路径。

## 7. 当前已实现能力（2026-03）
- 手动筛选 + 历史结果查询。
- 模拟交易买卖 + 持仓与账户资金。
- 定时筛选启停与状态查询。
- 回测摘要、回测历史、收益曲线、回测报告指标（最大回撤/夏普）。
- 回测对比能力：`/backtest/compare` 支持多任务并列指标与多曲线展示。
- 回测参数表单化（前后端联动）+ 前端本地持久化。
- 数据源运行时切换（AKShare/Tushare）与配置查询 API（`/settings/data-source`）。
- 数据源切换已覆盖手动筛选与自动调度筛选，并写入任务数据源字段。

## 8. 外部依赖与配置
- 数据源：`akshare`、`tushare`（切换到 Tushare 需配置 `INVESTMENT_TUSHARE_TOKEN` 或 `TUSHARE_TOKEN`）。
- 通知：邮件/企业微信配置通过环境变量读取。
- 运行时数据源：`INVESTMENT_DATA_SOURCE`（默认 `akshare`）。

## 9. 下一切片建议
- 回测报告导出（CSV/PDF 最小能力）。
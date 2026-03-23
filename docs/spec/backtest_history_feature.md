# 回测历史与收益曲线功能说明

## 概述

完成了PRD中P2阶段的"回测历史查询 & 收益曲线可视化"功能。系统现在可以记录、查询历史回测任务，并通过ECharts图表展示收益曲线。

## 新增功能

### 后端变更

#### 新增ORM模型
- **BacktestTask**: 记录每个回测任务的基本信息
  - 字段: name, start_date, end_date, initial_cash, final_equity, total_return_pct, trade_count, win_rate_pct, status
  - 关系: 一个Task对应多个Snapshot

- **BacktestSnapshot**: 记录回测过程中每个交易日的权益快照
  - 字段: snapshot_date, available_cash, position_value, total_equity, return_pct
  - 用于生成收益曲线数据

#### 新增API端点

| 端点 | 方法 | 功能 |
|------|------|------|
| `/backtest/run` | POST | 运行新的回测任务 |
| `/backtest/history` | GET | 获取历史回测任务列表(最近10条) |
| `/backtest/equity-curve/{task_id}` | GET | 获取指定任务的收益曲线数据点 |

#### 新增Service函数

- `run_backtest()`: 运行回测并生成每日快照
- `get_backtest_history()`: 查询回测历史
- `get_backtest_equity_curve()`: 获取收益曲线数据

### 前端变更

#### 新增Vue3类型
```typescript
type BacktestHistoryItem = {
  id: number
  name: string
  start_date: string
  end_date: string
  initial_cash: number
  final_equity: number | null
  total_return_pct: number
  trade_count: number
  win_rate_pct: number
  status: string
  created_at: string
}
```

#### 新增依赖
- ECharts 5.5.1 (用于图表渲染)

#### UI新增Section 5
显示:
- 回测历史表格（可查看最近10次回测）
- 运行回测按钮（手动触发新的回测）
- 点击表格行的"查看"按钮可加载并展示对应回测的收益曲线图表
- 收益曲线ECharts图表（平滑折线图，支持tooltip）

#### 新增函数
- `loadBacktestHistory()`: 加载回测历史
- `runBacktest()`: 触发新回测
- `loadEquityCurve()`: 加载并显示收益曲线
- `renderEquityCurveChart()`: 使用ECharts渲染图表

### 测试覆盖

新增5个单元测试（test_backtest_history.py）:
- test_run_backtest_creates_task: 验证task创建
- test_run_backtest_with_trades: 验证with trades的回测
- test_get_backtest_history: 验证历史查询
- test_get_backtest_history_limit: 验证limit参数
- test_get_backtest_equity_curve: 验证收益曲线数据

**总测试数: 37个 (32个原有 + 5个新增)**

## 代码变更统计

- src/backend/models.py: +40行 (新增2个ORM模型)
- src/backend/backtest/service.py: +200行 (新增3个service函数)
- src/backend/main.py: +80行 (新增3个API端点 + Response模型)
- src/frontend/src/App.vue: +100行 (新增UI和交互逻辑)
- src/frontend/src/style.css: +12行 (新增chart和button样式)
- src/frontend/package.json: +1行 (添加echarts依赖)
- src/tests/test_backtest_history.py: +150行 (新增测试)

## Git提交

1. `4fb4cf9`: feat: add backtest history tracking and equity curve snapshots
   - 后端实现: ORM模型、Service函数、API端点
   - 新增回测测试

2. `41ef2ef`: feat: add backtest history list and equity curve chart visualization
   - 前端实现: 回测历史表格、ECharts图表
   - 样式调整

## 使用案例

### 运行回测
```bash
POST /backtest/run
{
  "name": "January 2024 Backtest",
  "start_date": "2024-01-01",
  "end_date": "2024-01-31",
  "initial_cash": 100000
}
```

### 查看历史
```bash
GET /backtest/history?limit=10
```

### 获取收益曲线
```bash
GET /backtest/equity-curve/123
```

## 功能完整度

✅ 回测任务历史记录  
✅ 回测结果统计（收益率、胜率等）  
✅ 收益曲线每日快照记录  
✅ 回测历史列表查询  
✅ 收益曲线ECharts可视化  
✅ 单元测试覆盖  
✅ 前端集成完成  

## 近期增量（2026-03）

### 已完成
- [x] 回测参数表单化（名称/开始日期/结束日期/初始资金）
- [x] 前后端联动参数校验（日期区间合法性、初始资金 > 0）
- [x] 回测参数本地持久化（localStorage）

### 已完成切片（本轮）
- [x] 回测报告指标扩展：最大回撤、夏普比率

### 下一切片（待开发）
- [ ] 回测报告导出（CSV/PDF 最小能力）

### 新增切片（2026-03）
- [x] 数据源切换（AKShare/Tushare）：新增配置查询与切换 API
- [x] 筛选任务记录写入实际数据源（`screening_tasks.data_source`）
- [x] 数据源切换联动自动调度筛选（与手动筛选保持一致）
- [x] 前端新增数据源读取/切换入口并完成联调验证
- [x] 回测对比（并列指标 + 曲线对照）：新增 `/backtest/compare` 与前端多任务对比视图

## 后续improvements

- [ ] 支持多个回测配置模板
- [ ] 添加回测对比功能
- [ ] 导出回测报告（PDF/Excel）
- [ ] 实时回测进度显示

---

## 阶段状态摘要（按 AGENTS 规范）

### 当前阶段
- 阶段 4：迭代开发与审查。

### 当前进度
- 已完成回测历史、收益曲线、回测报告指标（最大回撤/夏普）。
- 已完成数据源切换（AKShare/Tushare）与手动/自动筛选联动。
- 已完成回测对比（多任务并列指标 + 多曲线对照）。
- 前后端联调完成，测试全绿。

### 已知问题
- 前端构建存在 chunk 体积告警（>500kB），当前不影响功能正确性。

### 风险项
- 切换到 Tushare 时依赖 token 与第三方可用性，需在部署环境配置密钥。
- 回测能力仍为 MVP 口径，报告导出与多任务对比尚未实现。

### 下一步计划
- 切片 1：回测报告导出（CSV/PDF 最小能力）。
- 切片 2：前端图表拆分与按需加载，降低构建产物体积。

### 当前限制
- 暂不覆盖实时行情与自动实盘交易（遵循 Not in Scope）。
- 前端仍为单页聚合实现，后续可按模块拆分。

### 决策变化
- 数据源策略从“AKShare 主 + Tushare 预留”升级为“运行时可切换”。
- 回测报告指标优先落地最大回撤与夏普，先满足可验证性与可展示性。

### 发布记录
- 本地开发验证通过：后端 `pytest -q src/tests`（51 passed）、前端 `npm run build`。

### 复盘结论
- 采用“单切片 + 测试先行 + 文档同步”的迭代方式可稳定推进。
- 后续应优先提升报告可用性（对比/导出），再考虑更复杂扩展。

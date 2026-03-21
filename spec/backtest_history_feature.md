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

- backend/models.py: +40行 (新增2个ORM模型)
- backend/backtest/service.py: +200行 (新增3个service函数)
- backend/main.py: +80行 (新增3个API端点 + Response模型)
- frontend/src/App.vue: +100行 (新增UI和交互逻辑)
- frontend/src/style.css: +12行 (新增chart和button样式)
- frontend/package.json: +1行 (添加echarts依赖)
- tests/test_backtest_history.py: +150行 (新增测试)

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

## 后续improvements

- [ ] 添加回测参数自定义（时间、初始资金等）
- [ ] 支持多个回测配置模板
- [ ] 添加回测对比功能
- [ ] 添加更多图表指标（最大回撤、夏普比率等）
- [ ] 导出回测报告（PDF/Excel）
- [ ] 实时回测进度显示

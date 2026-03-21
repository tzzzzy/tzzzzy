<script setup lang="ts">
import { computed, onMounted, ref, nextTick } from 'vue'
import * as echarts from 'echarts'

const apiBase = import.meta.env.VITE_API_BASE ?? 'http://127.0.0.1:8080'

type ScreeningResult = {
  id: number
  symbol: string
  name: string
  pattern_type: string
  buy_price: number
  stop_loss_price: number
  signal_date: string
  triggered_at: string
}

type Position = {
  symbol: string
  quantity: number
  avg_cost: number
}

type BacktestSummary = {
  initial_cash: number
  available_cash: number
  total_return_pct: number
  trade_count: number
  win_rate_pct: number
}

type SchedulerStatus = {
  running: boolean
  job_id: string
  trigger: string
}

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

const symbolsText = ref('000001,600000,000333')
const screeningStatus = ref('')
const screeningResults = ref<ScreeningResult[]>([])

const tradeSymbol = ref('000001')
const tradeQuantity = ref(100)
const tradePrice = ref(10)
const tradeMessage = ref('')
const accountCash = ref(0)
const positions = ref<Position[]>([])

const backtestSummary = ref<BacktestSummary | null>(null)
const schedulerStatus = ref<SchedulerStatus | null>(null)
const schedulerMessage = ref('')
const backtestHistory = ref<BacktestHistoryItem[]>([])
const selectedBacktestId = ref<number | null>(null)
const equipmentCurveData = ref<Array<{ date: string; return_pct: number }>>([]);
const busy = ref(false)

const hasResults = computed(() => screeningResults.value.length > 0)

async function requestJson<T>(path: string, options?: RequestInit): Promise<T> {
  const response = await fetch(`${apiBase}${path}`, {
    ...options,
    headers: {
      'Content-Type': 'application/json',
      ...(options?.headers ?? {}),
    },
  })

  if (!response.ok) {
    const body = await response.text()
    throw new Error(body || `Request failed: ${response.status}`)
  }

  return response.json() as Promise<T>
}

async function runScreening() {
  busy.value = true
  screeningStatus.value = ''
  try {
    const symbols = symbolsText.value
      .split(',')
      .map((item) => item.trim())
      .filter(Boolean)

    const runPayload = await requestJson<{
      task_id: number
      status: string
      passed_count: number
      notification_results: Array<{ channel: string; status: string; message: string }>
    }>('/screenings/run', {
      method: 'POST',
      body: JSON.stringify({ symbols }),
    })

    const notifyStatus = runPayload.notification_results
      .map((row) => `${row.channel}:${row.status}`)
      .join(', ')
    screeningStatus.value = `任务 #${runPayload.task_id} 状态: ${runPayload.status}，命中: ${runPayload.passed_count}，通知: ${notifyStatus}`
    await loadResults()
  } catch (error) {
    screeningStatus.value = `筛选失败: ${String(error)}`
  } finally {
    busy.value = false
  }
}

async function loadResults() {
  const payload = await requestJson<{ items: ScreeningResult[] }>('/screenings/results?limit=20')
  screeningResults.value = payload.items
}

async function buyStock() {
  await submitTrade('/trading/buy')
}

async function sellStock() {
  await submitTrade('/trading/sell')
}

async function submitTrade(path: '/trading/buy' | '/trading/sell') {
  busy.value = true
  tradeMessage.value = ''
  try {
    const payload = await requestJson<{ success: boolean; message: string; available_cash: number }>(path, {
      method: 'POST',
      body: JSON.stringify({
        symbol: tradeSymbol.value,
        quantity: tradeQuantity.value,
        price: tradePrice.value,
      }),
    })

    tradeMessage.value = payload.success ? '交易成功' : `交易失败: ${payload.message}`
    await loadTradingData()
    await loadBacktestSummary()
  } catch (error) {
    tradeMessage.value = `交易异常: ${String(error)}`
  } finally {
    busy.value = false
  }
}

async function loadTradingData() {
  const account = await requestJson<{ account_id: number; initial_cash: number; available_cash: number }>('/trading/account')
  accountCash.value = account.available_cash
  const positionPayload = await requestJson<{ items: Position[] }>('/trading/positions')
  positions.value = positionPayload.items
}

async function loadBacktestSummary() {
  backtestSummary.value = await requestJson<BacktestSummary>('/backtest/summary')
}

async function loadSchedulerStatus() {
  schedulerStatus.value = await requestJson<SchedulerStatus>('/scheduler/status')
}

async function startScheduler() {
  busy.value = true
  try {
    schedulerStatus.value = await requestJson<SchedulerStatus>('/scheduler/start', { method: 'POST' })
    schedulerMessage.value = '定时筛选已启动'
  } finally {
    busy.value = false
  }
}

async function stopScheduler() {
  busy.value = true
  try {
    schedulerStatus.value = await requestJson<SchedulerStatus>('/scheduler/stop', { method: 'POST' })
    schedulerMessage.value = '定时筛选已暂停'
  } finally {
    busy.value = false
  }
}

async function loadBacktestHistory() {
  const payload = await requestJson<{ items: BacktestHistoryItem[] }>('/backtest/history?limit=10')
  backtestHistory.value = payload.items
}

async function runBacktest() {
  busy.value = true
  try {
    const result = await requestJson<BacktestHistoryItem>('/backtest/run', {
      method: 'POST',
      body: JSON.stringify({
        name: '手动回测',
        start_date: '2024-01-01',
        end_date: '2024-12-31',
        initial_cash: 100000,
      }),
    })
    await loadBacktestHistory()
    selectedBacktestId.value = result.id
    await loadEquityCurve(result.id)
  } finally {
    busy.value = false
  }
}

async function loadEquityCurve(taskId: number) {
  const payload = await requestJson<{ points: Array<{ date: string; return_pct: number }> }>(`/backtest/equity-curve/${taskId}`)
  equipmentCurveData.value = payload.points
  await nextTick()
  renderEquityCurveChart()
}

function renderEquityCurveChart() {
  const charDiv = document.getElementById('equity-curve-chart')
  if (!charDiv || equipmentCurveData.value.length === 0) return

  const chart = echarts.init(charDiv)
  const dates = equipmentCurveData.value.map((p) => p.date)
  const returns = equipmentCurveData.value.map((p) => p.return_pct)

  const option: echarts.EChartsOption = {
    tooltip: {
      trigger: 'axis',
      formatter: (params: any) => {
        if (Array.isArray(params) && params[0]) {
          return `${params[0].name}: ${params[0].value.toFixed(3)}%`
        }
        return ''
      },
    },
    xAxis: {
      type: 'category',
      data: dates,
      boundaryGap: false,
    },
    yAxis: {
      type: 'value',
      axisLabel: { formatter: '{value}%' },
    },
    series: [
      {
        data: returns,
        type: 'line',
        smooth: true,
        itemStyle: { color: '#2E86AB' },
        areaStyle: { color: 'rgba(46, 134, 171, 0.2)' },
      },
    ],
  }
  chart.setOption(option)
  window.addEventListener('resize', () => chart.resize())
}

async function bootstrap() {
  busy.value = true
  try {
    await Promise.all([loadResults(), loadTradingData(), loadBacktestSummary(), loadSchedulerStatus(), loadBacktestHistory()])
  } finally {
    busy.value = false
  }
}

onMounted(() => {
  bootstrap().catch((error) => {
    screeningStatus.value = `初始化失败: ${String(error)}`
  })
})
</script>

<template>
  <main class="container">
    <h1>智能股票筛选系统（MVP）</h1>
    <p class="api">API: {{ apiBase }}</p>

    <section class="card">
      <h2>1. 筛选触发</h2>
      <div class="row">
        <input v-model="symbolsText" placeholder="股票代码，逗号分隔" />
        <button :disabled="busy" @click="runScreening">开始筛选</button>
      </div>
      <p class="hint" v-if="screeningStatus">{{ screeningStatus }}</p>

      <table v-if="hasResults">
        <thead>
          <tr>
            <th>代码</th>
            <th>名称</th>
            <th>形态</th>
            <th>买点</th>
            <th>止损</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="item in screeningResults" :key="item.id">
            <td>{{ item.symbol }}</td>
            <td>{{ item.name }}</td>
            <td>{{ item.pattern_type }}</td>
            <td>{{ item.buy_price.toFixed(3) }}</td>
            <td>{{ item.stop_loss_price.toFixed(3) }}</td>
          </tr>
        </tbody>
      </table>
      <p v-else class="hint">暂无筛选结果</p>
    </section>

    <section class="card">
      <h2>2. 模拟交易</h2>
      <p class="hint">可用资金：{{ accountCash.toFixed(2) }}</p>
      <div class="row">
        <input v-model="tradeSymbol" placeholder="股票代码" />
        <input v-model.number="tradeQuantity" type="number" min="1" placeholder="数量" />
        <input v-model.number="tradePrice" type="number" min="0.001" step="0.001" placeholder="价格" />
        <button :disabled="busy" @click="buyStock">买入</button>
        <button :disabled="busy" @click="sellStock">卖出</button>
      </div>
      <p class="hint" v-if="tradeMessage">{{ tradeMessage }}</p>

      <table v-if="positions.length">
        <thead>
          <tr>
            <th>代码</th>
            <th>数量</th>
            <th>均价</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="item in positions" :key="item.symbol">
            <td>{{ item.symbol }}</td>
            <td>{{ item.quantity }}</td>
            <td>{{ item.avg_cost.toFixed(3) }}</td>
          </tr>
        </tbody>
      </table>
      <p v-else class="hint">当前无持仓</p>
    </section>

    <section class="card">
      <h2>3. 定时筛选</h2>
      <div class="row">
        <button :disabled="busy" @click="startScheduler">启动定时任务</button>
        <button :disabled="busy" @click="stopScheduler">暂停定时任务</button>
      </div>
      <p class="hint" v-if="schedulerStatus">
        任务ID：{{ schedulerStatus.job_id }}，状态：{{ schedulerStatus.running ? '运行中' : '已暂停' }}
      </p>
      <p class="hint" v-if="schedulerMessage">{{ schedulerMessage }}</p>
    </section>

    <section class="card">
      <h2>4. 回测摘要</h2>
      <div v-if="backtestSummary" class="summary">
        <div>初始资金：{{ backtestSummary.initial_cash.toFixed(2) }}</div>
        <div>可用资金：{{ backtestSummary.available_cash.toFixed(2) }}</div>
        <div>收益率：{{ backtestSummary.total_return_pct.toFixed(3) }}%</div>
        <div>交易笔数：{{ backtestSummary.trade_count }}</div>
        <div>胜率：{{ backtestSummary.win_rate_pct.toFixed(2) }}%</div>
      </div>
      <p v-else class="hint">暂无回测数据</p>
    </section>

    <section class="card">
      <h2>5. 回测历史与收益曲线</h2>
      <div class="row">
        <button :disabled="busy" @click="runBacktest">运行回测</button>
      </div>

      <table v-if="backtestHistory.length" class="compact">
        <thead>
          <tr>
            <th>名称</th>
            <th>时间段</th>
            <th>收益率</th>
            <th>交易数</th>
            <th>胜率</th>
            <th></th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="item in backtestHistory" :key="item.id">
            <td>{{ item.name }}</td>
            <td>{{ item.start_date }} - {{ item.end_date }}</td>
            <td>{{ item.total_return_pct.toFixed(3) }}%</td>
            <td>{{ item.trade_count }}</td>
            <td>{{ item.win_rate_pct.toFixed(2) }}%</td>
            <td>
              <button @click="loadEquityCurve(item.id)" :disabled="busy" class="btn-small">查看</button>
            </td>
          </tr>
        </tbody>
      </table>
      <p v-else class="hint">暂无回测任务</p>

      <div id="equity-curve-chart" class="chart" v-if="equipmentCurveData.length"></div>
    </section>
  </main>
</template>

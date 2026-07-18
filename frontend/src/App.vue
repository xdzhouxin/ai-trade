<script setup lang="ts">
import { computed, nextTick, onMounted, ref, watch } from 'vue'
import * as echarts from 'echarts'
import { adjustVisibleWindow, aggregateBars, kdj, macd, movingAverage } from './chart-utils.js'

type IndexItem = { code: string; name: string; market: string; latest_date?: string; latest_close?: number }
type Bar = { date: string; open: number; high: number; low: number; close: number; volume?: number }
type ScreeningHit = { rule: string; code: string; name: string; date: string; metrics: { dif?: number; dea?: number; rising_days?: number; growth_rate?: number } }
type JobResult = { id: number; status: string; processed_count: number; error_message?: string }
type Timeframe = 'day' | 'week' | 'month'
type IndicatorType = 'volume' | 'macd' | 'kdj'

const indices = ref<IndexItem[]>([])
const selectedCode = ref('000300')
const bars = ref<Bar[]>([])
const hits = ref<ScreeningHit[]>([])
const loading = ref(false)
const error = ref('')
const timeframe = ref<Timeframe>('day')
const indicatorType = ref<IndicatorType>('volume')
const visibleWindow = ref(260)
const showMA5 = ref(false)
const showMA30 = ref(true)
const showMA60 = ref(false)
const klineElement = ref<HTMLElement | null>(null)
const indicatorElement = ref<HTMLElement | null>(null)
let klineChart: echarts.ECharts | null = null
let indicatorChart: echarts.ECharts | null = null
let zoomSyncAttached = false
let syncingZoom = false
const zoomRange = ref({ start: 0, end: 100 })

const selected = computed(() => indices.value.find((item) => item.code === selectedCode.value))
const timeframeLabel = computed(() => ({ day: '日', week: '周', month: '月' }[timeframe.value]))
const indicatorLabel = computed(() => ({ volume: '成交量', macd: 'MACD', kdj: 'KDJ' }[indicatorType.value]))
const crossHits = computed(() => hits.value.filter((item) => item.rule === 'macd_water_cross'))
const growthHits = computed(() => hits.value.filter((item) => item.rule === 'thirty_day_growth'))

async function request<T>(url: string): Promise<T> {
  const response = await fetch(url)
  if (!response.ok) throw new Error(await response.text())
  return response.json()
}

async function loadIndices() {
  indices.value = await request<IndexItem[]>('/api/indices')
  if (!indices.value.some((item) => item.code === selectedCode.value) && indices.value.length) selectedCode.value = indices.value[0].code
}

async function loadData() {
  loading.value = true
  error.value = ''
  try {
    const [barData, screeningData] = await Promise.all([
      request<Bar[]>(`/api/indices/${selectedCode.value}/bars`),
      request<ScreeningHit[]>('/api/screenings'),
    ])
    bars.value = barData
    hits.value = screeningData
    await nextTick()
    renderChart()
  } catch (exception) {
    error.value = exception instanceof Error ? exception.message : '加载失败'
  } finally {
    loading.value = false
  }
}

function changeVisibleWindow(direction: 'in' | 'out') {
  const total = aggregateBars(bars.value, timeframe.value).length
  visibleWindow.value = adjustVisibleWindow(Math.min(visibleWindow.value, total), total, direction)
  renderChart()
}

function syncZoomRange(source: echarts.ECharts, start: number, end: number) {
  if (syncingZoom) return
  zoomRange.value = { start, end }
  syncingZoom = true
  try {
    if (klineChart && klineChart !== source) {
      klineChart.setOption({ dataZoom: [{ start, end }] })
    }
    if (indicatorChart && indicatorChart !== source) {
      indicatorChart.setOption({ dataZoom: [{ start, end }, { start, end }] })
    }
  } finally {
    syncingZoom = false
  }
}

function attachZoomSync() {
  if (zoomSyncAttached || !klineChart || !indicatorChart) return
  const charts = [klineChart, indicatorChart]
  charts.forEach((source) => {
    source.on('datazoom', (event: any) => {
      if (syncingZoom) return
      const payload = event?.batch?.[0] || event
      const configuredZoom = source.getOption().dataZoom?.find((item: any) => source === indicatorChart ? item.type === 'slider' : item.type === 'inside')
      const start = Number(payload?.start ?? configuredZoom?.start)
      const end = Number(payload?.end ?? configuredZoom?.end)
      if (!Number.isFinite(start) || !Number.isFinite(end)) return
      syncZoomRange(source, start, end)
    })
  })
  zoomSyncAttached = true
}

function renderChart() {
  if (!klineElement.value || !indicatorElement.value) return
  if (!klineChart) klineChart = echarts.init(klineElement.value)
  if (!indicatorChart) indicatorChart = echarts.init(indicatorElement.value)
  const chartGroup = 'trade-chart-stack'
  klineChart.group = chartGroup
  indicatorChart.group = chartGroup
  echarts.connect(chartGroup)
  attachZoomSync()

  const displayBars = aggregateBars(bars.value, timeframe.value)
  const dates = displayBars.map((item) => item.date)
  const candle = displayBars.map((item) => [item.open, item.close, item.low, item.high])
  const closes = displayBars.map((item) => item.close)
  const volumes = displayBars.map((item) => item.volume || 0)
  const macdValues = macd(closes)
  const kdjValues = kdj(displayBars)
  const ma30 = movingAverage(closes, 30)
  const ma60 = movingAverage(closes, 60)
  const ma5 = movingAverage(closes, 5)
  const dif = macdValues.map((item) => item.dif)
  const dea = macdValues.map((item) => item.dea)
  const histogram = macdValues.map((item) => item.histogram)
  const kValues = kdjValues.map((item) => item.k)
  const dValues = kdjValues.map((item) => item.d)
  const jValues = kdjValues.map((item) => item.j)
  const maSuffix = timeframeLabel.value
  const windowSize = Math.min(visibleWindow.value, dates.length)
  const startPercent = dates.length > windowSize ? 100 - (windowSize / dates.length) * 100 : 0
  zoomRange.value = { start: startPercent, end: 100 }

  klineChart.setOption({
    replaceMerge: ['series'],
    animation: false,
    backgroundColor: '#ffffff',
    tooltip: { trigger: 'axis', axisPointer: { type: 'cross' } },
    grid: { left: 58, right: 24, top: 16, bottom: 30 },
    xAxis: { type: 'category', data: dates, boundaryGap: true, axisLabel: { color: '#687386' }, axisLine: { lineStyle: { color: '#d9dee7' } } },
    yAxis: { name: '价格', nameTextStyle: { color: '#8792a1', fontSize: 11 }, scale: true, splitLine: { lineStyle: { color: '#eef1f5' } }, axisLabel: { color: '#687386' } },
    dataZoom: [{ type: 'inside', start: startPercent, end: 100 }],
    series: [
      { name: 'K线', type: 'candlestick', data: candle, xAxisIndex: 0, yAxisIndex: 0, itemStyle: { color: '#17a673', color0: '#e05260', borderColor: '#17a673', borderColor0: '#e05260' } },
      ...(showMA5.value ? [{ name: `MA5${maSuffix}`, type: 'line', data: ma5, xAxisIndex: 0, yAxisIndex: 0, showSymbol: false, connectNulls: false, lineStyle: { color: '#19a57a', width: 1.5 } }] : []),
      ...(showMA30.value ? [{ name: `MA30${maSuffix}`, type: 'line', data: ma30, xAxisIndex: 0, yAxisIndex: 0, showSymbol: false, connectNulls: false, lineStyle: { color: '#2c6bed', width: 1.5 } }] : []),
      ...(showMA60.value ? [{ name: `MA60${maSuffix}`, type: 'line', data: ma60, xAxisIndex: 0, yAxisIndex: 0, showSymbol: false, connectNulls: false, lineStyle: { color: '#b064c8', width: 1.5 } }] : []),
    ],
  })

  const indicatorSeries = indicatorType.value === 'volume'
    ? [{ name: '成交量', type: 'bar', data: volumes, itemStyle: { color: '#b8c9dd' } }]
    : indicatorType.value === 'macd'
      ? [
          { name: 'DIF', type: 'line', data: dif, showSymbol: false, lineStyle: { color: '#2c6bed', width: 1.5 } },
          { name: 'DEA', type: 'line', data: dea, showSymbol: false, lineStyle: { color: '#e08a2e', width: 1.5 } },
          { name: 'MACD', type: 'bar', data: histogram, itemStyle: { color: (params: any) => params.value >= 0 ? '#8ecfb1' : '#f1abb1' } },
        ]
      : [
          { name: 'K', type: 'line', data: kValues, showSymbol: false, lineStyle: { color: '#19a57a', width: 1.5 } },
          { name: 'D', type: 'line', data: dValues, showSymbol: false, lineStyle: { color: '#e08a2e', width: 1.5 } },
          { name: 'J', type: 'line', data: jValues, showSymbol: false, lineStyle: { color: '#b064c8', width: 1.5 } },
        ]

  indicatorChart.setOption({
    replaceMerge: ['series'],
    animation: false,
    backgroundColor: '#ffffff',
    tooltip: { trigger: 'axis', axisPointer: { type: 'cross' } },
    grid: { left: 58, right: 24, top: 12, bottom: 42 },
    xAxis: { type: 'category', data: dates, boundaryGap: true, axisLabel: { color: '#687386' }, axisLine: { lineStyle: { color: '#d9dee7' } } },
    yAxis: { name: indicatorLabel.value, nameTextStyle: { color: '#8792a1', fontSize: 11 }, scale: true, splitLine: { lineStyle: { color: '#eef1f5' } }, axisLabel: { color: '#687386' } },
    dataZoom: [{ type: 'inside', start: startPercent, end: 100 }, { type: 'slider', start: startPercent, end: 100, bottom: 4, height: 18 }],
    series: indicatorSeries,
  })
}

async function runJob(kind: 'sync' | 'analyze') {
  loading.value = true
  error.value = ''
  try {
    const response = await fetch(`/api/jobs/${kind}`, { method: 'POST' })
    if (!response.ok) throw new Error(await response.text())
    const job = await response.json() as JobResult
    if (job.status === 'failed') throw new Error(job.error_message || '任务执行失败')
    await loadIndices()
    await loadData()
  } catch (exception) {
    error.value = exception instanceof Error ? exception.message : '任务失败'
  } finally {
    loading.value = false
  }
}

watch(selectedCode, loadData)
watch([timeframe, indicatorType, showMA5, showMA30, showMA60], renderChart)
onMounted(async () => {
  await loadIndices()
  await loadData()
  window.addEventListener('resize', () => {
    klineChart?.resize()
    indicatorChart?.resize()
  })
})
</script>

<template>
  <main class="app-shell">
    <header class="topbar">
      <div>
        <p class="eyebrow">QUANT RESEARCH DESK</p>
        <h1>指数研究台</h1>
      </div>
      <div class="top-actions">
        <button class="button quiet" :disabled="loading" @click="runJob('sync')">↻ 同步行情</button>
        <button class="button primary" :disabled="loading" @click="runJob('analyze')">运行分析</button>
      </div>
    </header>

    <section class="status-strip">
      <span class="status-dot" :class="{ busy: loading }"></span>
      <span>{{ loading ? '正在处理数据' : '数据服务已连接' }}</span>
      <span v-if="selected?.latest_date" class="muted">最近交易日 {{ selected.latest_date }}</span>
      <span v-if="error" class="error-text">{{ error }}</span>
    </section>

    <div class="workspace">
      <aside class="panel index-panel">
        <div class="panel-heading"><span>指数列表</span><span class="count">{{ indices.length }}</span></div>
        <button v-for="item in indices" :key="item.code" class="index-item" :class="{ active: item.code === selectedCode }" @click="selectedCode = item.code">
          <span><strong>{{ item.name }}</strong><small>{{ item.code }} · {{ item.market }}</small></span>
          <span class="index-price">{{ item.latest_close?.toFixed(2) || '--' }}</span>
        </button>
      </aside>

      <section class="panel chart-panel">
        <div class="chart-toolbar">
          <div><span class="title">{{ selected?.name || '指数' }}</span><span class="subtitle">{{ selected?.code }}</span></div>
          <div class="chart-options">
            <div class="timeframe-switch" aria-label="K线周期">
              <button v-for="item in [{ key: 'day', label: '日K' }, { key: 'week', label: '周K' }, { key: 'month', label: '月K' }]" :key="item.key" class="timeframe-button" :class="{ active: timeframe === item.key }" :aria-pressed="timeframe === item.key" @click="timeframe = item.key as Timeframe">{{ item.label }}</button>
            </div>
            <label class="ma-toggle"><input v-model="showMA5" type="checkbox" /> <span class="swatch green"></span>MA5{{ timeframeLabel }}</label>
            <label class="ma-toggle"><input v-model="showMA30" type="checkbox" /> <span class="swatch blue"></span>MA30{{ timeframeLabel }}</label>
            <label class="ma-toggle"><input v-model="showMA60" type="checkbox" /> <span class="swatch purple"></span>MA60{{ timeframeLabel }}</label>
            <div class="zoom-actions" aria-label="时间范围缩放">
              <button class="zoom-button" title="放大：缩窄时间范围" @click="changeVisibleWindow('in')">＋</button>
              <button class="zoom-button" title="缩小：扩大时间范围" @click="changeVisibleWindow('out')">－</button>
            </div>
            <span class="tag">{{ timeframeLabel }}线 · 不复权</span>
          </div>
        </div>
        <div class="subchart">
          <div class="subchart-heading">{{ timeframeLabel }} K 线 <span>收盘价与均线</span></div>
          <div ref="klineElement" class="subchart-canvas kline-chart"></div>
        </div>
        <div class="subchart">
          <div class="indicator-heading">
            <div class="subchart-heading">{{ indicatorLabel }} <span>跟随当前 K 线周期计算</span></div>
            <div class="indicator-switch" aria-label="下方指标">
              <button v-for="item in [{ key: 'volume', label: '成交量' }, { key: 'macd', label: 'MACD' }, { key: 'kdj', label: 'KDJ' }]" :key="item.key" class="indicator-button" :class="{ active: indicatorType === item.key }" :aria-pressed="indicatorType === item.key" @click="indicatorType = item.key as IndicatorType">{{ item.label }}</button>
            </div>
          </div>
          <div ref="indicatorElement" class="subchart-canvas indicator-chart"></div>
        </div>
        <div v-if="!bars.length && !loading" class="empty-chart">暂无历史数据，请先同步行情</div>
      </section>

      <aside class="signals-column">
        <section class="panel signal-panel">
          <div class="panel-heading"><span>水上金叉</span><span class="signal-count green">{{ crossHits.length }}</span></div>
          <div v-if="crossHits.length" class="signal-list"><button v-for="hit in crossHits" :key="`${hit.rule}-${hit.code}`" class="signal-row" @click="selectedCode = hit.code"><span><strong>{{ hit.name }}</strong><small>{{ hit.date }}</small></span><span class="metric">DIF {{ hit.metrics.dif?.toFixed(2) }}</span></button></div>
          <p v-else class="empty">最近一次分析暂无命中</p>
        </section>
        <section class="panel signal-panel">
          <div class="panel-heading"><span>30 日强势</span><span class="signal-count blue">{{ growthHits.length }}</span></div>
          <div v-if="growthHits.length" class="signal-list"><button v-for="hit in growthHits" :key="`${hit.rule}-${hit.code}`" class="signal-row" @click="selectedCode = hit.code"><span><strong>{{ hit.name }}</strong><small>上涨 {{ hit.metrics.rising_days }} 天</small></span><span class="metric positive">+{{ ((hit.metrics.growth_rate || 0) * 100).toFixed(1) }}%</span></button></div>
          <p v-else class="empty">最近一次分析暂无命中</p>
        </section>
      </aside>
    </div>
  </main>
</template>

<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import * as echarts from 'echarts'
import { adjustVisibleWindow, aggregateBars, kdj, macd, movingAverage } from './chart-utils.js'

type IndexItem = { code: string; name: string; market: string; latest_date?: string; latest_close?: number }
type Bar = { date: string; open: number; high: number; low: number; close: number; volume?: number }
type ScoreFactor = { key: string; name: string; score: number; max_score: number; detail: string }
type IndexScore = { code: string; name: string; algorithm_version: string; score_date?: string; available: boolean; total_score?: number; action?: 'buy' | 'watch' | 'reduce' | 'sell'; conclusion?: string; factors: ScoreFactor[]; message?: string }
type ScoreHistoryItem = { date: string; algorithm_version: string; available: boolean; total_score: number; action: 'buy' | 'watch' | 'reduce' | 'sell'; conclusion: string; factors: ScoreFactor[] }
type ScoreHistory = { code: string; name: string; algorithm_version: string; items: ScoreHistoryItem[] }
type ScoreBacktestBand = { key: string; label: string; min_score: number; max_score: number; sample_count: number; average_return_5?: number | null; average_return_10?: number | null; average_return_20?: number | null; win_rate_20?: number | null; average_max_drawdown_20?: number | null }
type FactorDiagnostic = { key: string; name: string; high_sample_count: number; low_sample_count: number; high_average_return_20?: number | null; low_average_return_20?: number | null; return_difference_20?: number | null }
type RegimeDiagnostic = { key: string; label: string; high_score_sample_count: number; other_sample_count: number; high_score_average_return_20?: number | null; other_average_return_20?: number | null; high_score_win_rate_20?: number | null; other_win_rate_20?: number | null }
type ScoreBacktest = { algorithm_version: string; holding_days: number; sample_start_date?: string; sample_end_date?: string; bands: ScoreBacktestBand[]; factor_diagnostics: FactorDiagnostic[]; regime_diagnostics: RegimeDiagnostic[] }
type ScoreModel = { value: string; label: string; description: string; is_default?: boolean }
type SharedCrosshair = { visible: boolean; left: number; top: number; height: number; date: string }
type KlineMetrics = { date: string; high: number; low: number; movingAverages: { label: string; value: number; color: string }[] }
type JobResult = { id: number; status: string; processed_count: number; error_message?: string }
type ScoreVersion = string
type Timeframe = 'day' | 'week' | 'month'
type IndicatorType = 'volume' | 'macd' | 'kdj' | 'score'
type StrategyBacktestConfig = { start_date?: string | null; end_date?: string | null; initial_cash: number; fee_rate: number; slippage_rate: number }
type StrategyBacktestSummary = { ending_equity?: number | null; total_return?: number | null; annualized_return?: number | null; max_drawdown?: number | null; trade_count: number; win_rate?: number | null; average_holding_days?: number | null }
type StrategyAllocationSummary = { ending_equity: number; total_return: number; annualized_return?: number | null; max_drawdown?: number | null; rebalance_count: number; average_exposure?: number | null }
type StrategyBacktestBenchmark = { ending_equity: number; total_return: number; annualized_return?: number | null; max_drawdown?: number | null }
type StrategyEquityPoint = { date: string; equity: number; allocation_equity?: number | null; allocation_position_ratio?: number | null; benchmark_equity?: number | null; positioned: boolean }
type StrategyTrade = { side: string; signal_date: string; trade_date: string; score: number; price: number; holding_days?: number | null; realized_return?: number | null }
type StrategyBacktest = { algorithm_version: string; config: StrategyBacktestConfig; summary: StrategyBacktestSummary; allocation_summary?: StrategyAllocationSummary | null; benchmark?: StrategyBacktestBenchmark | null; equity_curve: StrategyEquityPoint[]; trades: StrategyTrade[]; message?: string | null }

const indices = ref<IndexItem[]>([])
const selectedCode = ref('000300')
const selectedScoreVersion = ref<ScoreVersion>('v3')
const bars = ref<Bar[]>([])
const indexScore = ref<IndexScore | null>(null)
const scoreHistory = ref<ScoreHistoryItem[]>([])
const scoreBacktest = ref<ScoreBacktest | null>(null)
const scorePopoverVisible = ref(false)
const scoreHistoryLoading = ref(false)
const backtestLoading = ref(false)
const strategyBacktest = ref<StrategyBacktest | null>(null)
const strategyLoading = ref(false)
const strategyModalOpen = ref(false)
const strategyChartElement = ref<HTMLElement | null>(null)
const strategyChartError = ref('')
const strategyStartDate = ref('')
const strategyEndDate = ref('')
const strategyInitialCash = ref('100000')
const strategyFeeRate = ref('0.0003')
const strategySlippageRate = ref('0.0005')
const loading = ref(false)
const error = ref('')
const timeframe = ref<Timeframe>('day')
const indicatorType = ref<IndicatorType>('volume')
const visibleWindow = ref(260)
const movingAveragePeriods = [5, 10, 20, 30, 60, 120, 250]
const movingAverageColors: Record<number, string> = {
  5: '#f72585',
  10: '#ff7a00',
  20: '#00bcd4',
  30: '#4361ee',
  60: '#8b5cf6',
  120: '#16a34a',
  250: '#d4a000',
}
const selectedMovingAveragePeriods = ref<number[]>([...movingAveragePeriods])
const chartDates = ref<string[]>([])
const sharedCrosshair = ref<SharedCrosshair>({ visible: false, left: 0, top: 0, height: 0, date: '' })
const hoveredKlineMetrics = ref<KlineMetrics | null>(null)
const chartPanelElement = ref<HTMLElement | null>(null)
const klineElement = ref<HTMLElement | null>(null)
const indicatorElement = ref<HTMLElement | null>(null)
let klineChart: echarts.ECharts | null = null
let indicatorChart: echarts.ECharts | null = null
let strategyChart: echarts.ECharts | null = null
let strategyChartDom: HTMLElement | null = null
let resizeHandler: (() => void) | null = null
let keydownHandler: ((event: KeyboardEvent) => void) | null = null
let tooltipIsolationAttached = false
let zoomSyncAttached = false
let syncingZoom = false
const zoomRange = ref({ start: 0, end: 100 })
let renderedBars: Bar[] = []
let renderedMovingAverages = new Map<number, (number | null)[]>()
let renderedMaSuffix = '日'

const selected = computed(() => indices.value.find((item) => item.code === selectedCode.value))
const timeframeLabel = computed(() => ({ day: '日', week: '周', month: '月' }[timeframe.value]))
const indicatorLabel = computed(() => ({ volume: '成交量', macd: 'MACD', kdj: 'KDJ', score: '历史评分' }[indicatorType.value]))
const scoreActionClass = computed(() => indexScore.value?.action || 'watch')
const scoreVersionOptions = ref<ScoreModel[]>([
  { value: 'v2', label: 'V2', description: '原五因子评分' },
  { value: 'v3', label: 'V3', description: '趋势增强仓位版' },
])

function versionQuery() {
  return `algorithm_version=${selectedScoreVersion.value}`
}

function defaultMovingAveragePeriods() {
  return timeframe.value === 'day' ? [...movingAveragePeriods] : [5, 10, 20]
}

async function request<T>(url: string): Promise<T> {
  const response = await fetch(url)
  if (!response.ok) throw new Error(await response.text())
  return response.json()
}

async function loadScoreModels() {
  try {
    const models = await request<{ version: string; label: string; description: string; is_default?: boolean }[]>('/api/score-models')
    if (!models.length) return
    scoreVersionOptions.value = models.map((item) => ({ value: item.version, label: item.label, description: item.description, is_default: item.is_default }))
    if (!scoreVersionOptions.value.some((item) => item.value === selectedScoreVersion.value)) {
      selectedScoreVersion.value = scoreVersionOptions.value.find((item) => !item.is_default)?.value || scoreVersionOptions.value[0].value
    }
  } catch {
    scoreVersionOptions.value = [
      { value: 'v2', label: 'V2', description: '原五因子评分' },
      { value: 'v3', label: 'V3', description: '趋势增强仓位版' },
    ]
  }
}

function strategyQuery() {
  const params = new URLSearchParams()
  params.set('algorithm_version', selectedScoreVersion.value)
  if (strategyStartDate.value) params.set('start_date', strategyStartDate.value)
  if (strategyEndDate.value) params.set('end_date', strategyEndDate.value)
  params.set('initial_cash', strategyInitialCash.value || '100000')
  params.set('fee_rate', strategyFeeRate.value || '0.0003')
  params.set('slippage_rate', strategySlippageRate.value || '0.0005')
  return params.toString()
}

function formatNumber(value: number | null | undefined, digits = 2) {
  return value === null || value === undefined || !Number.isFinite(value) ? '--' : value.toLocaleString('zh-CN', { maximumFractionDigits: digits, minimumFractionDigits: digits })
}

function formatStrategyPercent(value: number | null | undefined) {
  return value === null || value === undefined ? '--' : `${value >= 0 ? '+' : ''}${(value * 100).toFixed(2)}%`
}

function metricClass(value: number | null | undefined) {
  return { positive: (value ?? 0) > 0, negative: (value ?? 0) < 0 }
}

function formatTradeSide(side: string) {
  return side === 'buy' ? '买入' : side === 'sell' ? '卖出' : side
}

function renderStrategyChart() {
  if (!strategyModalOpen.value || !strategyChartElement.value || !strategyBacktest.value?.equity_curve?.length) return
  if (!strategyChart || strategyChartDom !== strategyChartElement.value) {
    strategyChart?.dispose()
    strategyChartDom = strategyChartElement.value
    strategyChart = echarts.init(strategyChartElement.value)
  }
  const points = strategyBacktest.value.equity_curve
  strategyChart.clear()
  strategyChart.setOption({
    animation: false,
    grid: { left: 48, right: 12, top: 20, bottom: 28 },
    tooltip: { trigger: 'axis' },
    legend: { top: 0, textStyle: { fontSize: 10 } },
    xAxis: { type: 'category', data: points.map((item) => item.date), axisLabel: { color: '#687386', fontSize: 10, hideOverlap: true } },
    yAxis: { type: 'value', scale: true, axisLabel: { color: '#687386', fontSize: 10 }, splitLine: { lineStyle: { color: '#eef1f5' } } },
    series: [
      { name: '原策略净值', type: 'line', data: points.map((item) => item.equity), showSymbol: false, lineStyle: { color: '#2258c6', width: 1.7 } },
      { name: '仓位策略', type: 'line', data: points.map((item) => item.allocation_equity), showSymbol: false, lineStyle: { color: '#c43e4f', width: 2.2 } },
      { name: '买入持有', type: 'line', data: points.map((item) => item.benchmark_equity), showSymbol: false, lineStyle: { color: '#e08a2e', width: 1.5 } },
    ],
  })
}

async function loadStrategyBacktest() {
  const requestCode = selectedCode.value
  strategyLoading.value = true
  strategyChartError.value = ''
  strategyBacktest.value = null
  if (strategyChart) strategyChart.clear()
  let shouldRenderChart = false
  try {
    const result = await request<StrategyBacktest>(`/api/indices/${requestCode}/strategy-backtest?${strategyQuery()}`)
    if (selectedCode.value !== requestCode) return
    strategyBacktest.value = result
    shouldRenderChart = true
  } catch (exception) {
    if (selectedCode.value === requestCode) strategyChartError.value = exception instanceof Error ? exception.message : '策略回测加载失败'
  } finally {
    if (selectedCode.value === requestCode) {
      strategyLoading.value = false
      if (shouldRenderChart) {
        await nextTick()
        renderStrategyChart()
      }
    }
  }
}

function openStrategyModal() {
  strategyModalOpen.value = true
  nextTick(() => {
    renderStrategyChart()
    strategyChart?.resize()
  })
}

function closeStrategyModal() {
  strategyModalOpen.value = false
}

watch(strategyModalOpen, async (isOpen) => {
  document.body.classList.toggle('modal-open', isOpen)
  if (isOpen) {
    await nextTick()
    renderStrategyChart()
    strategyChart?.resize()
  }
})

async function rerunStrategyBacktest() {
  await loadStrategyBacktest()
}

async function loadIndices() {
  indices.value = await request<IndexItem[]>('/api/indices')
  if (!indices.value.some((item) => item.code === selectedCode.value) && indices.value.length) selectedCode.value = indices.value[0].code
}

async function loadData() {
  loading.value = true
  backtestLoading.value = true
  error.value = ''
  void loadStrategyBacktest()
  try {
    const [barData, scoreData, backtestData] = await Promise.all([
      request<Bar[]>(`/api/indices/${selectedCode.value}/bars`),
      request<IndexScore>(`/api/indices/${selectedCode.value}/score?${versionQuery()}`),
      request<ScoreBacktest>(`/api/score-backtest?${versionQuery()}`),
    ])
    bars.value = barData
    indexScore.value = scoreData
    scoreBacktest.value = backtestData
    scoreHistory.value = []
    await loadScoreHistory()
    await nextTick()
    renderChart()
  } catch (exception) {
    error.value = exception instanceof Error ? exception.message : '加载失败'
  } finally {
    loading.value = false
    backtestLoading.value = false
  }
}

async function loadScoreHistory() {
  if (scoreHistoryLoading.value || scoreHistory.value.length) return
  scoreHistoryLoading.value = true
  try {
    const data = await request<ScoreHistory>(`/api/indices/${selectedCode.value}/score/history?${versionQuery()}`)
    scoreHistory.value = data.items
    await nextTick()
    renderChart()
  } catch (exception) {
    error.value = exception instanceof Error ? exception.message : '历史评分加载失败'
  } finally {
    scoreHistoryLoading.value = false
  }
}

function selectScoreIndicator() {
  indicatorType.value = 'score'
  renderChart()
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
    if (klineChart && klineChart !== source) klineChart.setOption({ dataZoom: [{ id: 'kline-zoom', start, end }] })
    if (indicatorChart && indicatorChart !== source) indicatorChart.setOption({ dataZoom: [{ id: 'indicator-zoom', start, end }] })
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
      const start = Number(payload?.start)
      const end = Number(payload?.end)
      if (Number.isFinite(start) && Number.isFinite(end)) syncZoomRange(source, start, end)
    })
  })
  zoomSyncAttached = true
}

function formatScoreTooltip(params: any[]) {
  const item = scoreHistory.value.find((historyItem) => historyItem.date === params?.[0]?.axisValue)
  if (!item) return ''
  const factorRows = item.factors.map((factor) => (
    `<div style="display:flex;justify-content:space-between;gap:16px;margin-top:5px"><span>${factor.name} · ${factor.detail}</span><b>${factor.score} / ${factor.max_score}</b></div>`
  )).join('')
  return `<div style="min-width:260px"><strong>${item.date}</strong><div style="margin-top:7px"><b style="font-size:18px">${item.total_score}</b> / 100　${item.conclusion}</div>${factorRows}</div>`
}

function formatKlineTooltip(params: any[]) {
  const candle = params.find((item) => item.seriesType === 'candlestick')
  const close = Number(candle?.value?.[1])
  return Number.isFinite(close) ? `<b>收盘 ${close.toFixed(2)}</b>` : ''
}

function formatKlineMetric(value: number) {
  return value.toFixed(2)
}

function formatPercent(value: number | null | undefined) {
  return value === null || value === undefined ? '--' : `${value >= 0 ? '+' : ''}${(value * 100).toFixed(1)}%`
}

function updateKlineMetrics(index: number) {
  const bar = renderedBars[index]
  if (!bar) return
  hoveredKlineMetrics.value = {
    date: bar.date,
    high: bar.high,
    low: bar.low,
    movingAverages: selectedMovingAveragePeriods.value.flatMap((period) => {
      const value = renderedMovingAverages.get(period)?.[index]
      return value === null || value === undefined
        ? []
        : [{ label: `MA${period}${renderedMaSuffix}`, value, color: movingAverageColors[period] }]
    }),
  }
}

function resetKlineMetrics() {
  updateKlineMetrics(renderedBars.length - 1)
  hideSharedCrosshair()
}

function attachTooltipIsolation() {
  if (tooltipIsolationAttached || !klineChart || !indicatorChart || !klineElement.value || !indicatorElement.value) return
  klineChart.getZr().on('mousemove', () => indicatorChart?.dispatchAction({ type: 'hideTip' }))
  indicatorChart.getZr().on('mousemove', () => klineChart?.dispatchAction({ type: 'hideTip' }))
  klineElement.value.addEventListener('mouseenter', () => indicatorChart?.dispatchAction({ type: 'hideTip' }))
  indicatorElement.value.addEventListener('mouseenter', () => klineChart?.dispatchAction({ type: 'hideTip' }))
  tooltipIsolationAttached = true
}

function updateSharedCrosshair(event: MouseEvent) {
  if (!chartPanelElement.value || !klineElement.value || !indicatorElement.value || !chartDates.value.length) return
  const source = event.currentTarget as HTMLElement
  const panelRect = chartPanelElement.value.getBoundingClientRect()
  const sourceRect = source.getBoundingClientRect()
  const klineRect = klineElement.value.getBoundingClientRect()
  const indicatorRect = indicatorElement.value.getBoundingClientRect()
  const leftPadding = 58
  const rightPadding = 24
  const x = Math.max(leftPadding, Math.min(event.clientX - sourceRect.left, sourceRect.width - rightPadding))
  const visibleStart = Math.round((chartDates.value.length - 1) * zoomRange.value.start / 100)
  const visibleEnd = Math.round((chartDates.value.length - 1) * zoomRange.value.end / 100)
  const visibleIndex = visibleStart + Math.ceil((visibleEnd - visibleStart) * (x - leftPadding) / (sourceRect.width - leftPadding - rightPadding))
  const index = Math.max(0, Math.min(chartDates.value.length - 1, visibleIndex))
  const date = chartDates.value[index]
  updateKlineMetrics(index)
  const top = klineRect.top - panelRect.top + 16
  sharedCrosshair.value = {
    visible: true,
    left: sourceRect.left - panelRect.left + x,
    top,
    height: indicatorRect.bottom - panelRect.top - top - 8,
    date,
  }
}

function hideSharedCrosshair() {
  sharedCrosshair.value.visible = false
}

function renderChart() {
  if (!klineElement.value || !indicatorElement.value) return
  if (!klineChart) klineChart = echarts.init(klineElement.value)
  if (!indicatorChart) indicatorChart = echarts.init(indicatorElement.value)
  attachTooltipIsolation()
  attachZoomSync()

  const displayBars = aggregateBars(bars.value, timeframe.value)
  const dates = displayBars.map((item) => item.date)
  chartDates.value = dates
  const candle = displayBars.map((item) => [item.open, item.close, item.low, item.high])
  const closes = displayBars.map((item) => item.close)
  const volumes = displayBars.map((item) => item.volume || 0)
  const macdValues = macd(closes)
  const kdjValues = kdj(displayBars)
  const dif = macdValues.map((item) => item.dif)
  const dea = macdValues.map((item) => item.dea)
  const histogram = macdValues.map((item) => item.histogram)
  const kValues = kdjValues.map((item) => item.k)
  const dValues = kdjValues.map((item) => item.d)
  const jValues = kdjValues.map((item) => item.j)
  const maSuffix = timeframeLabel.value
  const movingAverageValues = new Map(selectedMovingAveragePeriods.value.map((period) => [period, movingAverage(closes, period)]))
  renderedBars = displayBars
  renderedMovingAverages = movingAverageValues
  renderedMaSuffix = maSuffix
  updateKlineMetrics(displayBars.length - 1)
  const movingAverageSeries = selectedMovingAveragePeriods.value.map((period) => ({
    name: `MA${period}${maSuffix}`,
    type: 'line',
    data: movingAverageValues.get(period),
    xAxisIndex: 0,
    yAxisIndex: 0,
    showSymbol: false,
    connectNulls: false,
    lineStyle: { color: movingAverageColors[period], width: 1.2 },
  }))
  const isScoreChart = indicatorType.value === 'score'
  const scoreByDate = new Map(scoreHistory.value.map((item) => [item.date, item]))
  const alignedScoreValues = dates.map((date) => scoreByDate.get(date)?.total_score ?? null)
  const windowSize = Math.min(visibleWindow.value, dates.length)
  const startPercent = dates.length > windowSize ? 100 - (windowSize / dates.length) * 100 : 0
  zoomRange.value = { start: startPercent, end: 100 }

  klineChart.clear()
  klineChart.setOption({
    replaceMerge: ['series'],
    animation: false,
    backgroundColor: '#ffffff',
    tooltip: { trigger: 'axis', axisPointer: { type: 'cross', label: { show: false } }, formatter: formatKlineTooltip },
    grid: { left: 58, right: 24, top: 16, bottom: 12 },
    xAxis: { type: 'category', data: dates, boundaryGap: true, axisLabel: { show: false }, axisTick: { show: false }, axisLine: { show: false } },
    yAxis: { name: '价格', nameTextStyle: { color: '#8792a1', fontSize: 11 }, scale: true, splitLine: { lineStyle: { color: '#eef1f5' } }, axisLabel: { color: '#687386' } },
    dataZoom: [{ id: 'kline-zoom', type: 'inside', start: startPercent, end: 100, zoomOnMouseWheel: false, moveOnMouseWheel: false, moveOnMouseMove: false }],
    series: [
      { name: 'K线', type: 'candlestick', data: candle, xAxisIndex: 0, yAxisIndex: 0, itemStyle: { color: '#e05260', color0: '#17a673', borderColor: '#e05260', borderColor0: '#17a673' } },
      ...movingAverageSeries,
    ],
  })

  const indicatorSeries = isScoreChart
    ? [{ name: '总分', type: 'line', data: alignedScoreValues, showSymbol: false, smooth: true, connectNulls: false, lineStyle: { color: '#2258c6', width: 2 }, areaStyle: { color: 'rgba(34, 88, 198, .12)' } }]
    : indicatorType.value === 'volume'
      ? [{ name: '成交量', type: 'bar', data: volumes, itemStyle: { color: '#b8c9dd' } }]
      : indicatorType.value === 'macd'
        ? [
            { name: 'DIF', type: 'line', data: dif, showSymbol: false, lineStyle: { color: '#2c6bed', width: 1.5 } },
            { name: 'DEA', type: 'line', data: dea, showSymbol: false, lineStyle: { color: '#e08a2e', width: 1.5 } },
            { name: 'MACD', type: 'bar', data: histogram, itemStyle: { color: (params: any) => params.value >= 0 ? '#f1abb1' : '#8ecfb1' } },
          ]
        : [
            { name: 'K', type: 'line', data: kValues, showSymbol: false, lineStyle: { color: '#19a57a', width: 1.5 } },
            { name: 'D', type: 'line', data: dValues, showSymbol: false, lineStyle: { color: '#e08a2e', width: 1.5 } },
            { name: 'J', type: 'line', data: jValues, showSymbol: false, lineStyle: { color: '#b064c8', width: 1.5 } },
          ]

  indicatorChart.clear()
  indicatorChart.setOption({
    replaceMerge: ['series'],
    animation: false,
    backgroundColor: '#ffffff',
    tooltip: isScoreChart
      ? { trigger: 'axis', axisPointer: { type: 'cross', label: { show: false } }, formatter: formatScoreTooltip }
      : { trigger: 'axis', axisPointer: { type: 'cross', label: { show: false } } },
    grid: { left: 58, right: 24, top: 12, bottom: 42 },
    xAxis: { type: 'category', data: dates, boundaryGap: true, axisLabel: { color: '#687386', hideOverlap: true }, axisLine: { lineStyle: { color: '#d9dee7' } } },
    yAxis: isScoreChart
      ? { name: '总分', nameTextStyle: { color: '#8792a1', fontSize: 11 }, min: 0, max: 100, interval: 20, splitLine: { lineStyle: { color: '#eef1f5' } }, axisLabel: { color: '#687386' } }
      : { name: indicatorLabel.value, nameTextStyle: { color: '#8792a1', fontSize: 11 }, scale: true, splitLine: { lineStyle: { color: '#eef1f5' } }, axisLabel: { color: '#687386' } },
    dataZoom: [{ id: 'indicator-zoom', type: 'slider', start: startPercent, end: 100, bottom: 3, height: 14 }],
    series: indicatorSeries,
  })
}

async function syncMarket() {
  loading.value = true
  error.value = ''
  try {
    const response = await fetch('/api/jobs/sync', { method: 'POST' })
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
watch(selectedScoreVersion, loadData)
watch(timeframe, () => {
  selectedMovingAveragePeriods.value = defaultMovingAveragePeriods()
  renderChart()
})
watch([indicatorType, selectedMovingAveragePeriods], renderChart, { deep: true })
onMounted(async () => {
  await loadScoreModels()
  await loadIndices()
  await loadData()
  resizeHandler = () => {
    klineChart?.resize()
    indicatorChart?.resize()
    strategyChart?.resize()
  }
  keydownHandler = (event: KeyboardEvent) => {
    if (event.key === 'Escape' && strategyModalOpen.value) closeStrategyModal()
  }
  window.addEventListener('resize', resizeHandler)
  window.addEventListener('keydown', keydownHandler)
})
onBeforeUnmount(() => {
  if (resizeHandler) window.removeEventListener('resize', resizeHandler)
  if (keydownHandler) window.removeEventListener('keydown', keydownHandler)
  document.body.classList.remove('modal-open')
  klineChart?.dispose()
  indicatorChart?.dispose()
  strategyChart?.dispose()
  klineChart = null
  indicatorChart = null
  strategyChart = null
  strategyChartDom = null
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
        <button class="button quiet" :disabled="loading" @click="syncMarket">↻ 同步行情</button>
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

      <section ref="chartPanelElement" class="panel chart-panel">
        <div class="chart-toolbar">
          <div><span class="title">{{ selected?.name || '指数' }}</span><span class="subtitle">{{ selected?.code }}</span></div>
          <div class="chart-options">
            <div class="timeframe-switch" aria-label="K线周期">
              <button v-for="item in [{ key: 'day', label: '日K' }, { key: 'week', label: '周K' }, { key: 'month', label: '月K' }]" :key="item.key" class="timeframe-button" :class="{ active: timeframe === item.key }" :aria-pressed="timeframe === item.key" @click="timeframe = item.key as Timeframe">{{ item.label }}</button>
            </div>
            <details class="ma-selector">
              <summary>均线 <span>{{ selectedMovingAveragePeriods.length }}</span></summary>
              <div class="ma-options" aria-label="均线选择">
                <label v-for="period in movingAveragePeriods" :key="period" class="ma-option"><input v-model="selectedMovingAveragePeriods" type="checkbox" :value="period" /><i :style="{ background: movingAverageColors[period] }"></i>MA{{ period }}{{ timeframeLabel }}</label>
              </div>
            </details>
            <div class="zoom-actions" aria-label="时间范围缩放">
              <button class="zoom-button" title="放大：缩窄时间范围" @click="changeVisibleWindow('in')">＋</button>
              <button class="zoom-button" title="缩小：扩大时间范围" @click="changeVisibleWindow('out')">－</button>
            </div>
            <span class="tag">{{ timeframeLabel }}线 · 不复权</span>
          </div>
        </div>
        <div class="subchart">
          <div class="subchart-heading">{{ timeframeLabel }} K 线 <span>收盘价与均线</span></div>
          <div v-if="hoveredKlineMetrics" class="kline-metrics" aria-live="polite">
            <span class="kline-metric-date">{{ hoveredKlineMetrics.date }}</span>
            <span>最高 {{ formatKlineMetric(hoveredKlineMetrics.high) }}</span>
            <span>最低 {{ formatKlineMetric(hoveredKlineMetrics.low) }}</span>
            <span v-for="item in hoveredKlineMetrics.movingAverages" :key="item.label" :style="{ color: item.color }">{{ item.label }} {{ formatKlineMetric(item.value) }}</span>
          </div>
          <div ref="klineElement" class="subchart-canvas kline-chart" @mousemove="updateSharedCrosshair($event)" @mouseleave="resetKlineMetrics"></div>
        </div>
        <div class="subchart">
            <div class="indicator-heading">
            <div class="subchart-heading">{{ indicatorLabel }} <span>{{ indicatorType === 'score' ? '读取同步评分记录' : '跟随当前 K 线周期计算' }}</span></div>
            <div class="indicator-switch" aria-label="下方指标">
              <button v-for="item in [{ key: 'volume', label: '成交量' }, { key: 'macd', label: 'MACD' }, { key: 'kdj', label: 'KDJ' }]" :key="item.key" class="indicator-button" :class="{ active: indicatorType === item.key }" :aria-pressed="indicatorType === item.key" @click="indicatorType = item.key as IndicatorType">{{ item.label }}</button>
              <div class="score-button-wrap" @mouseenter="scorePopoverVisible = true" @mouseleave="scorePopoverVisible = false" @focusin="scorePopoverVisible = true" @focusout="scorePopoverVisible = false">
                <button class="score-button" :class="{ active: indicatorType === 'score' }" type="button" aria-label="查看历史指数评分" :aria-expanded="scorePopoverVisible" @click="selectScoreIndicator">评分</button>
                <div v-if="scorePopoverVisible && indexScore" class="score-popover" role="tooltip">
                  <template v-if="indexScore.available">
                    <div class="score-popover-heading"><span>评分明细</span><span>{{ indexScore.score_date }}</span></div>
                    <div class="score-popover-summary"><strong>{{ indexScore.total_score }}</strong><span>/ 100</span><b class="decision" :class="scoreActionClass">{{ indexScore.conclusion }}</b></div>
                    <div v-for="factor in indexScore.factors" :key="factor.key" class="score-popover-row"><span>{{ factor.name }}</span><strong>{{ factor.score }} / {{ factor.max_score }}</strong><small>{{ factor.detail }}</small></div>
                  </template>
                  <p v-else class="score-popover-empty">{{ indexScore.message || '暂无评分数据' }}</p>
                </div>
              </div>
            </div>
          </div>
          <div ref="indicatorElement" class="subchart-canvas indicator-chart" @mousemove="updateSharedCrosshair($event)" @mouseleave="resetKlineMetrics"></div>
          <div v-if="indicatorType === 'score' && !scoreHistory.length" class="score-chart-empty">{{ scoreHistoryLoading ? '正在读取历史评分…' : '暂无已保存的历史评分，请先同步行情' }}</div>
        </div>
        <div v-if="sharedCrosshair.visible" class="shared-crosshair" :style="{ left: `${sharedCrosshair.left}px`, top: `${sharedCrosshair.top}px`, height: `${sharedCrosshair.height}px` }">
          <span class="shared-crosshair-date">{{ sharedCrosshair.date }}</span>
        </div>
        <div v-if="!bars.length && !loading" class="empty-chart">暂无历史数据，请先同步行情</div>
      </section>

      <aside class="signals-column">
        <section class="panel score-panel">
          <div class="panel-heading"><span>指数评分</span><span v-if="indexScore?.score_date" class="score-date">{{ selectedScoreVersion.toUpperCase() }} · {{ indexScore.score_date }}</span></div>
          <div class="score-version-switch" role="group" aria-label="评分模型版本">
            <button v-for="version in scoreVersionOptions" :key="version.value" type="button" :class="{ active: selectedScoreVersion === version.value }" @click="selectedScoreVersion = version.value"><strong>{{ version.label }}</strong><small>{{ version.description }}</small></button>
          </div>
          <div v-if="loading && !indexScore" class="empty">正在计算评分…</div>
          <template v-else-if="indexScore?.available">
            <div class="score-summary">
              <div><span class="score-label">总分</span><strong>{{ indexScore.total_score }}</strong><span class="score-max">/ 100</span></div>
              <span class="decision" :class="scoreActionClass">{{ indexScore.conclusion }}</span>
            </div>
            <p class="score-hint">{{ selectedScoreVersion.toUpperCase() }} 模型 · 基于当前日线数据，供研究参考</p>
            <div class="score-list">
              <div v-for="factor in indexScore.factors" :key="factor.key" class="score-row">
                <div class="score-row-top"><strong>{{ factor.name }}</strong><span>{{ factor.score }} / {{ factor.max_score }}</span></div>
                <div class="score-track"><i :style="{ width: `${factor.score / factor.max_score * 100}%` }"></i></div>
                <small>{{ factor.detail }}</small>
              </div>
            </div>
          </template>
          <p v-else class="empty">{{ indexScore?.message || '暂无评分数据，请先同步行情' }}</p>
        </section>
        <section class="panel backtest-panel">
          <div class="panel-heading"><span>评分有效性</span><span class="score-date">全市场 · {{ selectedScoreVersion.toUpperCase() }} · 历史回测</span></div>
          <p v-if="backtestLoading" class="empty">正在计算历史表现…</p>
          <template v-else-if="scoreBacktest">
            <p class="backtest-meta">评分后 {{ scoreBacktest.holding_days }} 个交易日；{{ scoreBacktest.sample_start_date }} 至 {{ scoreBacktest.sample_end_date }}</p>
            <div class="backtest-table-wrap">
              <table class="backtest-table">
                <thead><tr><th>分数</th><th>样本</th><th>5日</th><th>10日</th><th>20日</th><th>胜率</th><th>回撤</th></tr></thead>
                <tbody>
                  <tr v-for="band in scoreBacktest.bands" :key="band.key">
                    <th>{{ band.label }}</th><td>{{ band.sample_count }}</td>
                    <td :class="{ positive: (band.average_return_5 || 0) > 0, negative: (band.average_return_5 || 0) < 0 }">{{ formatPercent(band.average_return_5) }}</td>
                    <td :class="{ positive: (band.average_return_10 || 0) > 0, negative: (band.average_return_10 || 0) < 0 }">{{ formatPercent(band.average_return_10) }}</td>
                    <td :class="{ positive: (band.average_return_20 || 0) > 0, negative: (band.average_return_20 || 0) < 0 }">{{ formatPercent(band.average_return_20) }}</td>
                    <td>{{ formatPercent(band.win_rate_20) }}</td>
                    <td :class="{ negative: (band.average_max_drawdown_20 || 0) < 0 }">{{ formatPercent(band.average_max_drawdown_20) }}</td>
                  </tr>
                </tbody>
              </table>
            </div>
            <details class="diagnostic-details">
              <summary>模型诊断 <span>因子贡献与环境分层</span></summary>
              <h3>因子贡献 <small>高分≥80% · 低分&lt;40%</small></h3>
              <div class="backtest-table-wrap"><table class="backtest-table"><thead><tr><th>因子</th><th>高分样本</th><th>高分20日</th><th>低分样本</th><th>低分20日</th><th>收益差</th></tr></thead><tbody><tr v-for="item in scoreBacktest.factor_diagnostics" :key="item.key"><th>{{ item.name }}</th><td>{{ item.high_sample_count }}</td><td :class="{ positive: (item.high_average_return_20 || 0) > 0, negative: (item.high_average_return_20 || 0) < 0 }">{{ formatPercent(item.high_average_return_20) }}</td><td>{{ item.low_sample_count }}</td><td :class="{ positive: (item.low_average_return_20 || 0) > 0, negative: (item.low_average_return_20 || 0) < 0 }">{{ formatPercent(item.low_average_return_20) }}</td><td :class="{ positive: (item.return_difference_20 || 0) > 0, negative: (item.return_difference_20 || 0) < 0 }">{{ formatPercent(item.return_difference_20) }}</td></tr></tbody></table></div>
              <h3>环境分层 <small>高分≥80 与其他评分</small></h3>
              <div class="backtest-table-wrap"><table class="backtest-table"><thead><tr><th>环境</th><th>高分样本</th><th>高分20日</th><th>其他样本</th><th>其他20日</th></tr></thead><tbody><tr v-for="item in scoreBacktest.regime_diagnostics" :key="item.key"><th>{{ item.label }}</th><td>{{ item.high_score_sample_count }}</td><td :class="{ positive: (item.high_score_average_return_20 || 0) > 0, negative: (item.high_score_average_return_20 || 0) < 0 }">{{ formatPercent(item.high_score_average_return_20) }}</td><td>{{ item.other_sample_count }}</td><td :class="{ positive: (item.other_average_return_20 || 0) > 0, negative: (item.other_average_return_20 || 0) < 0 }">{{ formatPercent(item.other_average_return_20) }}</td></tr></tbody></table></div>
            </details>
          </template>
          <p v-else class="empty">暂无足够历史样本，完成行情同步后重试</p>
        </section>
        <section class="panel strategy-entry-panel">
          <div class="panel-heading strategy-heading">
            <span><b>策略回测</b><small>{{ selectedScoreVersion.toUpperCase() }} · 原策略 vs 仓位策略 vs 基准</small></span>
            <i>{{ strategyLoading ? '加载中…' : strategyBacktest ? '已生成' : '可配置' }}</i>
          </div>
          <p class="strategy-entry-copy">以弹窗查看完整参数、净值曲线、基准对比和交易明细。</p>
          <div v-if="strategyBacktest?.summary" class="strategy-entry-summary">
            <span>仓位策略 <b :class="metricClass(strategyBacktest.allocation_summary?.total_return)">{{ formatStrategyPercent(strategyBacktest.allocation_summary?.total_return) }}</b></span>
            <span>原策略 <b :class="metricClass(strategyBacktest.summary.total_return)">{{ formatStrategyPercent(strategyBacktest.summary.total_return) }}</b></span>
            <span>交易数 <b>{{ strategyBacktest.summary.trade_count }}</b></span>
          </div>
          <button class="button primary strategy-open-button" type="button" @click="openStrategyModal">打开策略回测</button>
        </section>
      </aside>
    </div>

    <teleport to="body">
      <div v-if="strategyModalOpen" class="strategy-modal-backdrop" role="presentation" @click.self="closeStrategyModal">
        <section class="strategy-modal" role="dialog" aria-modal="true" aria-labelledby="strategy-modal-title">
          <header class="strategy-modal-header">
            <div>
              <p class="eyebrow">STRATEGY BACKTEST</p>
              <h2 id="strategy-modal-title">策略回测</h2>
              <span>对比原全仓/空仓策略、仓位策略与买入持有基准</span>
            </div>
            <button class="strategy-modal-close" type="button" aria-label="关闭策略回测弹窗" @click="closeStrategyModal">×</button>
          </header>
          <div class="strategy-modal-body">
            <form class="strategy-form" @submit.prevent="rerunStrategyBacktest">
              <label><span>开始日期</span><input v-model="strategyStartDate" name="start_date" type="date" /></label>
              <label><span>结束日期</span><input v-model="strategyEndDate" name="end_date" type="date" /></label>
              <label><span>初始资金</span><input v-model="strategyInitialCash" name="initial_cash" inputmode="decimal" /></label>
              <label><span>手续费率</span><input v-model="strategyFeeRate" name="fee_rate" inputmode="decimal" /></label>
              <label><span>滑点率</span><input v-model="strategySlippageRate" name="slippage_rate" inputmode="decimal" /></label>
              <button class="button primary strategy-submit" type="submit" :disabled="strategyLoading">{{ strategyLoading ? '回测中…' : '重新回测' }}</button>
            </form>
            <p v-if="strategyLoading" class="empty">正在加载策略回测…</p>
            <p v-else-if="strategyChartError" class="empty error-text-inline">{{ strategyChartError }}</p>
            <template v-else-if="strategyBacktest">
              <p v-if="strategyBacktest.message" class="strategy-message">{{ strategyBacktest.message }}</p>
              <template v-if="strategyBacktest.summary">
                <div class="strategy-kpis">
                  <span class="strategy-kpi primary"><small>仓位策略收益</small><b :class="metricClass(strategyBacktest.allocation_summary?.total_return)">{{ formatStrategyPercent(strategyBacktest.allocation_summary?.total_return) }}</b></span>
                  <span class="strategy-kpi"><small>原策略收益</small><b :class="metricClass(strategyBacktest.summary.total_return)">{{ formatStrategyPercent(strategyBacktest.summary.total_return) }}</b></span>
                  <span class="strategy-kpi danger"><small>仓位策略回撤</small><b>{{ formatStrategyPercent(strategyBacktest.allocation_summary?.max_drawdown) }}</b></span>
                  <span class="strategy-kpi"><small>仓位期末资产</small><b>{{ formatNumber(strategyBacktest.allocation_summary?.ending_equity) }}</b></span>
                </div>
                <div class="strategy-stats">
                  <span>交易数 <b>{{ strategyBacktest.summary.trade_count }}</b></span>
                  <span>调仓次数 <b>{{ strategyBacktest.allocation_summary?.rebalance_count ?? '--' }}</b></span>
                  <span>平均仓位 <b>{{ formatStrategyPercent(strategyBacktest.allocation_summary?.average_exposure) }}</b></span>
                  <span>胜率 <b>{{ formatStrategyPercent(strategyBacktest.summary.win_rate) }}</b></span>
                  <span>成本 <b>{{ strategyBacktest.config.fee_rate }} / {{ strategyBacktest.config.slippage_rate }}</b></span>
                </div>
                <div v-if="strategyBacktest.benchmark" class="strategy-comparison">
                  <span><small>仓位策略</small><b :class="metricClass(strategyBacktest.allocation_summary?.total_return)">{{ formatStrategyPercent(strategyBacktest.allocation_summary?.total_return) }}</b></span>
                  <span><small>原策略</small><b :class="metricClass(strategyBacktest.summary.total_return)">{{ formatStrategyPercent(strategyBacktest.summary.total_return) }}</b></span>
                  <span><small>基准收益</small><b :class="metricClass(strategyBacktest.benchmark.total_return)">{{ formatStrategyPercent(strategyBacktest.benchmark.total_return) }}</b></span>
                  <span><small>仓位期末</small><b>{{ formatNumber(strategyBacktest.allocation_summary?.ending_equity) }}</b></span>
                  <span><small>基准期末</small><b>{{ formatNumber(strategyBacktest.benchmark.ending_equity) }}</b></span>
                </div>
                <p class="strategy-rule-note">仓位策略：80+ 满仓，70–79 九成，60–69 八成，40–59 六成半，39 以下保留半仓底仓。</p>
                <div ref="strategyChartElement" class="strategy-chart" aria-label="原策略、仓位策略与买入持有曲线"></div>
                <h3 class="strategy-section-title">交易明细 <small>{{ strategyBacktest.trades.length }} 笔</small></h3>
                <div class="strategy-backtest-table-wrap">
                  <table class="backtest-table strategy-trade-table">
                    <thead><tr><th>方向</th><th>信号日期</th><th>成交日期</th><th>评分</th><th>成交价</th><th>持有天数</th><th>已实现收益</th></tr></thead>
                    <tbody><tr v-for="(trade, index) in strategyBacktest.trades" :key="`${trade.trade_date}-${index}`"><th><span class="trade-side" :class="trade.side">{{ formatTradeSide(trade.side) }}</span></th><td>{{ trade.signal_date }}</td><td>{{ trade.trade_date }}</td><td>{{ trade.score }}</td><td>{{ formatNumber(trade.price) }}</td><td>{{ trade.holding_days ?? '--' }}</td><td :class="metricClass(trade.realized_return)">{{ formatStrategyPercent(trade.realized_return) }}</td></tr></tbody>
                  </table>
                </div>
              </template>
            </template>
            <p v-else class="empty">暂无策略回测数据</p>
          </div>
        </section>
      </div>
    </teleport>
  </main>
</template>

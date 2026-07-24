# K 线 Hover 指标条 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** K 线 hover 仅显示收盘价，并在 K 线面板顶部实时展示同日最高、最低和已启用 MA 值。

**Architecture:** `App.vue` 从当前周期聚合的 K 线和已计算的 MA 序列派生一个响应式指标条对象；共享十字线的鼠标索引同时更新它。ECharts K 线 tooltip 使用 formatter 只输出收盘价，模板和 CSS 在画布上方呈现自适应指标条。

**Tech Stack:** Vue 3、TypeScript、ECharts、Node assert、Vite。

---

### Task 1: 固化 Hover UI 合同

**Files:**
- Modify: `frontend/tests/chart-layout.test.mjs`
- Test: `frontend/tests/chart-layout.test.mjs`

- [ ] **Step 1: 写入指标条和单字段 K 线 tooltip 的失败断言。**

```js
assert.match(source, /const hoveredKlineMetrics/)
assert.match(source, /function formatKlineTooltip/)
assert.match(source, /class="kline-metrics"/)
assert.match(source, /formatter: formatKlineTooltip/)
assert.match(source, /@mouseleave="resetKlineMetrics"/)
```

- [ ] **Step 2: 运行测试并确认红灯。**

Run: `npm run test:chart`

Expected: `chart-layout.test.mjs` 因缺少 `hoveredKlineMetrics`、`formatKlineTooltip` 和 `kline-metrics` 失败。

### Task 2: 实现实时指标条和精简 tooltip

**Files:**
- Modify: `frontend/src/App.vue`
- Modify: `frontend/src/style.css`
- Test: `frontend/tests/chart-layout.test.mjs`

- [ ] **Step 1: 从聚合后 OHLC 和当前勾选 MA 序列创建最后交易日的指标条数据。**

```ts
const hoveredKlineMetrics = ref<KlineMetrics | null>(null)
function updateKlineMetrics(index: number) {
  const bar = renderedBars[index]
  if (!bar) return
  hoveredKlineMetrics.value = {
    date: bar.date,
    high: bar.high,
    low: bar.low,
    movingAverages: selectedMovingAveragePeriods.value.map((period) => ({
      label: `MA${period}${maSuffix}`,
      value: renderedMovingAverages.get(period)?.[index] ?? null,
      color: movingAverageColors[period],
    })).filter((item) => item.value !== null),
  }
}
function resetKlineMetrics() { updateKlineMetrics(renderedBars.length - 1) }
```

- [ ] **Step 2: 在共享十字线鼠标处理逻辑中以同一可见索引更新指标条。**

```ts
const index = Math.max(0, Math.min(chartDates.value.length - 1, visibleIndex))
updateSharedCrosshairForIndex(index)
updateKlineMetrics(index, displayBars, maValues)
```

- [ ] **Step 3: 让 K 线 tooltip 只显示收盘价。**

```ts
function formatKlineTooltip(params: any[]) {
  const candle = params.find((item) => item.seriesType === 'candlestick')
  return candle ? `<b>收盘 ${Number(candle.value[1]).toFixed(2)}</b>` : ''
}
```

- [ ] **Step 4: 渲染顶部指标条并添加自适应样式。**

```vue
<div class="kline-metrics" aria-live="polite">
  <span class="kline-metric-date">{{ hoveredKlineMetrics?.date }}</span>
  <span>最高 {{ hoveredKlineMetrics?.high }}</span>
  <span>最低 {{ hoveredKlineMetrics?.low }}</span>
  <span v-for="ma in hoveredKlineMetrics?.movingAverages" :style="{ color: ma.color }">{{ ma.label }} {{ ma.value }}</span>
</div>
```

- [ ] **Step 5: 运行前端测试与生产构建。**

Run: `npm run test:chart && npm run build`

Expected: 测试和构建通过。

### Task 3: 浏览器回归检查

**Files:**
- Verify: `http://127.0.0.1:5174/`

- [ ] **Step 1: 在 K 线和下方指标区域移动鼠标，检查顶部指标条日期与十字线时间一致。**

- [ ] **Step 2: 确认 K 线 tooltip 只显示收盘价，MA 指标条只展示当前勾选项。**

- [ ] **Step 3: 确认鼠标离开后指标条恢复最后交易日，且窄视口没有水平滚动条。**

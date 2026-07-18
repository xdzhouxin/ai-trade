import assert from 'node:assert/strict'
import { adjustVisibleWindow, aggregateBars, kdj, macd, movingAverage } from '../src/chart-utils.js'

assert.deepEqual(movingAverage([10, 20, 30, 40], 3), [null, null, 20, 30])
assert.deepEqual(movingAverage([10, 20], 3), [null, null])

const dailyBars = [
  { date: '2026-07-01', open: 10, high: 12, low: 9, close: 11, volume: 100 },
  { date: '2026-07-02', open: 11, high: 13, low: 10, close: 12, volume: 200 },
  { date: '2026-07-03', open: 12, high: 14, low: 11, close: 13, volume: 300 },
  { date: '2026-07-06', open: 13, high: 15, low: 12, close: 14, volume: 400 },
]
assert.deepEqual(aggregateBars(dailyBars, 'week').map((bar) => [bar.date, bar.open, bar.high, bar.low, bar.close, bar.volume]), [
  ['2026-07-03', 10, 14, 9, 13, 600],
  ['2026-07-06', 13, 15, 12, 14, 400],
])
assert.equal(aggregateBars(dailyBars, 'month').length, 1)
assert.equal(macd(Array.from({ length: 30 }, (_, index) => index + 1)).length, 30)
assert.deepEqual(kdj(Array.from({ length: 10 }, (_, index) => ({ high: 10 + index, low: 10 + index, close: 10 + index })))[0], { k: 50, d: 50, j: 50 })
assert.equal(kdj(dailyBars).length, dailyBars.length)
assert.equal(adjustVisibleWindow(260, 1000, 'in'), 192)
assert.equal(adjustVisibleWindow(260, 1000, 'out'), 351)
assert.equal(adjustVisibleWindow(100, 100, 'out'), 100)
console.log('chart-utils tests passed')

export function movingAverage(values, period) {
  if (period <= 0) throw new Error('period must be positive')
  const result = []
  let sum = 0
  for (let index = 0; index < values.length; index += 1) {
    sum += Number(values[index])
    if (index >= period) sum -= Number(values[index - period])
    result.push(index + 1 < period ? null : Number((sum / period).toFixed(4)))
  }
  return result
}

export function ema(values, period) {
  if (!values.length) return []
  const alpha = 2 / (period + 1)
  const result = [Number(values[0])]
  for (let index = 1; index < values.length; index += 1) {
    result.push((Number(values[index]) - result[index - 1]) * alpha + result[index - 1])
  }
  return result
}

export function macd(values, fast = 12, slow = 26, signal = 9) {
  const fastEma = ema(values, fast)
  const slowEma = ema(values, slow)
  const dif = fastEma.map((value, index) => value - slowEma[index])
  const dea = ema(dif, signal)
  return dif.map((value, index) => ({
    dif: Number(value.toFixed(8)),
    dea: Number(dea[index].toFixed(8)),
    histogram: Number(((value - dea[index]) * 2).toFixed(8)),
  }))
}

export function kdj(bars, period = 9) {
  let previousK = 50
  let previousD = 50
  return bars.map((bar, index) => {
    const window = bars.slice(Math.max(0, index - period + 1), index + 1)
    const highest = Math.max(...window.map((item) => Number(item.high)))
    const lowest = Math.min(...window.map((item) => Number(item.low)))
    const rsv = highest === lowest ? 50 : ((Number(bar.close) - lowest) / (highest - lowest)) * 100
    const currentK = previousK * (2 / 3) + rsv / 3
    const currentD = previousD * (2 / 3) + currentK / 3
    const currentJ = currentK * 3 - currentD * 2
    previousK = currentK
    previousD = currentD
    return {
      k: Number(currentK.toFixed(8)),
      d: Number(currentD.toFixed(8)),
      j: Number(currentJ.toFixed(8)),
    }
  })
}

export function adjustVisibleWindow(current, total, direction, minimum = 30) {
  if (total <= 0) return 0
  const factor = 1.35
  const next = direction === 'in'
    ? Math.floor(current / factor)
    : Math.ceil(current * factor)
  return Math.min(total, Math.max(minimum, next))
}

function weekKey(dateText) {
  const date = new Date(`${dateText}T00:00:00Z`)
  const day = date.getUTCDay()
  const offset = day === 0 ? 6 : day - 1
  date.setUTCDate(date.getUTCDate() - offset)
  return date.toISOString().slice(0, 10)
}

export function aggregateBars(bars, timeframe = 'day') {
  if (timeframe === 'day') return bars
  const groups = new Map()
  for (const bar of bars) {
    const key = timeframe === 'week' ? weekKey(bar.date) : bar.date.slice(0, 7)
    if (!groups.has(key)) groups.set(key, [])
    groups.get(key).push(bar)
  }
  return Array.from(groups.values()).map((items) => ({
    date: items[items.length - 1].date,
    open: items[0].open,
    high: Math.max(...items.map((item) => item.high)),
    low: Math.min(...items.map((item) => item.low)),
    close: items[items.length - 1].close,
    volume: items.reduce((total, item) => total + (item.volume || 0), 0),
  }))
}

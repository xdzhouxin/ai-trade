# V2 评分交易策略回测 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 为单个指数提供按 V2 评分仅做多、次日开盘成交的历史策略回测，并在指数评分侧栏呈现收益、净值、基准和交易记录。

**Architecture:** 新增无数据库依赖的回测纯函数，按评分日的下一交易日开盘模拟全仓买卖；接口读取单指数日线与快照后调用它。Vue 在指数切换时请求结果，并在右栏折叠面板显示指标、净值曲线和交易记录。

**Tech Stack:** Python 3、FastAPI、SQLAlchemy、Pydantic、Vue 3、ECharts、Node assert、Vite。

---

### Task 1: 策略引擎的失败测试

**Files:**
- Create: `backend/tests/test_strategy_backtest.py`
- Test: `backend/tests/test_strategy_backtest.py`

- [ ] **Step 1: 使用六根连续日线和一个 85 分信号，断言买入发生在评分日下一根日线开盘。**

```python
result = calculate_strategy_backtest([snapshot(bars[0].trade_date, 85)], bars, initial_cash=100_000, fee_rate=0, slippage_rate=0)
trade = result["trades"][0]
self.assertEqual(trade["signal_date"], bars[0].trade_date)
self.assertEqual(trade["trade_date"], bars[1].trade_date)
self.assertEqual(trade["price"], bars[1].open)
```

- [ ] **Step 2: 加入 39 分清仓、重复买卖信号去重、手续费滑点、日期裁剪、末日估值、最大回撤和基准的断言。**

```python
self.assertEqual([item["side"] for item in result["trades"]], ["buy", "sell"])
self.assertEqual(result["summary"]["trade_count"], 2)
self.assertAlmostEqual(result["benchmark"]["total_return"], 0.10, places=6)
```

- [ ] **Step 3: 加入末日买入信号和不足两根日线用例，断言无交易且返回 `message`。**

```python
empty = calculate_strategy_backtest([snapshot(bars[-1].trade_date, 85)], bars)
self.assertEqual(empty["trades"], [])
self.assertIsNotNone(empty["message"])
```

- [ ] **Step 4: 运行测试确认红灯。**

Run: `PYTHONPATH=backend python3 -m unittest backend/tests/test_strategy_backtest.py -v`

Expected: FAIL，缺少 `app.strategy_backtest`。

### Task 2: 无前视的仅做多策略引擎

**Files:**
- Create: `backend/app/strategy_backtest.py`
- Test: `backend/tests/test_strategy_backtest.py`

- [ ] **Step 1: 定义默认资金 100000、单边费率 0.03%、单边滑点 0.05% 及买入 80/卖出 39 阈值。**

```python
DEFAULT_INITIAL_CASH = 100_000.0
DEFAULT_FEE_RATE = 0.0003
DEFAULT_SLIPPAGE_RATE = 0.0005
BUY_SCORE, SELL_SCORE = 80, 39
```

- [ ] **Step 2: 建立评分日到分数的映射，最多遍历到倒数第二根日线；买入价为下一日开盘乘 `(1 + slippage_rate)`，卖出价为下一日开盘乘 `(1 - slippage_rate)`。**

```python
signal_by_date = {_field(item, "trade_date"): int(_field(item, "total_score")) for item in snapshots}
score = signal_by_date.get(_field(bar, "trade_date"))
next_bar = bars[position + 1]
```

- [ ] **Step 3: 空仓且分数不少于 80 时全仓买入；持仓且分数不高于 39 时全仓卖出。每根日线以收盘价生成 `equity_curve`，重复同向信号不交易。**

```python
gross_cost = cash / (1 + fee_rate)
units = gross_cost / execution_price
cash -= gross_cost * (1 + fee_rate)
curve.append({"date": trade_date, "equity": cash + units * close, "positioned": units > 0})
```

- [ ] **Step 4: 计算期末资产、累计/年化收益、最大回撤、已平仓交易胜率和平均持仓天数；以区间首日开盘买入并持有为基准。**

```python
peak = max(peak, point["equity"])
max_drawdown = min(max_drawdown, point["equity"] / peak - 1)
annualized_return = (1 + total_return) ** (365 / calendar_days) - 1 if calendar_days > 0 else None
```

- [ ] **Step 5: 返回 `config`、`summary`、`benchmark`、`equity_curve`、`trades` 和可选 `message`。**

- [ ] **Step 6: 运行引擎测试确认绿灯。**

Run: `PYTHONPATH=backend python3 -m unittest backend/tests/test_strategy_backtest.py -v`

Expected: PASS。

- [ ] **Step 7: 提交该任务。**

Run: `git add backend/app/strategy_backtest.py backend/tests/test_strategy_backtest.py && git commit -m "feat: add score strategy backtest engine"`

### Task 3: FastAPI 合同与查询参数

**Files:**
- Modify: `backend/app/schemas.py`
- Modify: `backend/app/main.py`
- Modify: `backend/tests/test_score_api.py`

- [ ] **Step 1: 定义配置、汇总、基准、净值点、交易和完整响应模型。**

```python
class StrategyBacktestSummaryResponse(BaseModel):
    ending_equity: float
    total_return: Optional[float]
    annualized_return: Optional[float]
    max_drawdown: Optional[float]
    trade_count: int

class StrategyBacktestConfigResponse(BaseModel):
    start_date: Optional[date]
    end_date: Optional[date]
    initial_cash: float
    fee_rate: float
    slippage_rate: float

class StrategyBacktestEquityPointResponse(BaseModel):
    date: date
    equity: float
    benchmark_equity: Optional[float]
    positioned: bool

class StrategyBacktestTradeResponse(BaseModel):
    side: str
    signal_date: date
    trade_date: date
    score: int
    price: float
    holding_days: Optional[int]
    realized_return: Optional[float]

class IndexStrategyBacktestResponse(BaseModel):
    code: str
    name: str
    config: StrategyBacktestConfigResponse
    summary: StrategyBacktestSummaryResponse
    equity_curve: list[StrategyBacktestEquityPointResponse] = []
    trades: list[StrategyBacktestTradeResponse] = []
```

- [ ] **Step 2: 先写端点测试，验证指定指数、配置回显和成交日严格晚于信号日。**

```python
response = get_index_strategy_backtest("000300", initial_cash=50_000, fee_rate=0, slippage_rate=0, session=session)
self.assertEqual(response.code, "000300")
self.assertEqual(response.config.initial_cash, 50_000)
self.assertEqual(response.trades[0].trade_date, bars[1].trade_date)
```

- [ ] **Step 3: 实现 `GET /api/indices/{code}/strategy-backtest`：复用 `find_index`，读取该指数排序后的 `DailyBar` 与 `IndexScoreSnapshot`，校验资金为正且成本非负后调用引擎。**

```python
@app.get("/api/indices/{code}/strategy-backtest", response_model=IndexStrategyBacktestResponse)
def get_index_strategy_backtest(code: str, start_date: Optional[date] = None, end_date: Optional[date] = None, initial_cash: float = DEFAULT_INITIAL_CASH, fee_rate: float = DEFAULT_FEE_RATE, slippage_rate: float = DEFAULT_SLIPPAGE_RATE, session: Session = Depends(get_session)):
    if initial_cash <= 0 or fee_rate < 0 or slippage_rate < 0:
        raise HTTPException(status_code=422, detail="回测资金必须大于零，成本不能为负")
```

- [ ] **Step 4: 运行接口和全量后端测试。**

Run: `PYTHONPATH=backend python3 -m unittest discover -s backend/tests -v`

Expected: PASS。

- [ ] **Step 5: 提交该任务。**

Run: `git add backend/app/main.py backend/app/schemas.py backend/tests/test_score_api.py && git commit -m "feat: expose score strategy backtest"`

### Task 4: 右侧策略回测面板

**Files:**
- Modify: `frontend/src/App.vue`
- Modify: `frontend/src/style.css`
- Modify: `frontend/tests/chart-layout.test.mjs`

- [ ] **Step 1: 先为接口、策略面板、两条净值线和横向交易表添加前端合同。**

```javascript
assert.match(source, /\/strategy-backtest/)
assert.match(source, /策略回测/)
assert.match(source, /策略净值/)
assert.match(source, /买入持有/)
assert.match(source, /strategyBacktest/)
assert.match(styles, /\.strategy-backtest-table-wrap\s*\{[^}]*overflow-x:\s*auto/)
```

- [ ] **Step 2: 添加 `StrategyBacktest` 类型、开始/结束日期、初始资金、手续费和滑点状态及加载函数；切换指数时重置旧回测。策略接口失败只显示策略面板错误。**

```typescript
const strategyBacktest = ref<StrategyBacktest | null>(null)
const strategyBacktestLoading = ref(false)
const strategyStartDate = ref('')
const strategyEndDate = ref('')
const strategyInitialCash = ref(100000)
const strategyFeeRate = ref(0.0003)
const strategySlippageRate = ref(0.0005)
async function loadStrategyBacktest() {
  strategyBacktestLoading.value = true
  const query = new URLSearchParams({ initial_cash: String(strategyInitialCash.value), fee_rate: String(strategyFeeRate.value), slippage_rate: String(strategySlippageRate.value) })
  if (strategyStartDate.value) query.set('start_date', strategyStartDate.value)
  if (strategyEndDate.value) query.set('end_date', strategyEndDate.value)
  try { strategyBacktest.value = await request<StrategyBacktest>(`/api/indices/${selectedCode.value}/strategy-backtest?${query}`) }
  finally { strategyBacktestLoading.value = false }
}
```

- [ ] **Step 3: 在“评分有效性”后增加默认折叠的“策略回测”区，提供日期、初始资金、手续费、滑点输入与“重新回测”按钮；显示累计/年化收益、最大回撤、交易数、胜率、期末资产、基准收益和成本配置。**

```vue
<details class="strategy-backtest-details">
  <summary>策略回测 <span>评分≥80 买入 · ≤39 卖出</span></summary>
  <form @submit.prevent="loadStrategyBacktest"><input v-model="strategyStartDate" type="date"><input v-model.number="strategyInitialCash" type="number" min="1"><button>重新回测</button></form>
  <div class="strategy-metrics"><div><small>累计收益</small><strong>{{ formatPercent(strategyBacktest.summary.total_return) }}</strong></div></div>
</details>
```

- [ ] **Step 4: 创建独立 `strategyChart`，在同一横轴以 `equity_curve` 绘制“策略净值”和“买入持有”；无曲线时渲染 `message`。**

```typescript
series: [
  { name: '策略净值', type: 'line', showSymbol: false, data: strategyBacktest.value.equity_curve.map((point) => point.equity) },
  { name: '买入持有', type: 'line', showSymbol: false, data: strategyBacktest.value.equity_curve.map((point) => point.benchmark_equity) },
]
```

- [ ] **Step 5: 增加可横向滚动交易表，显示方向、信号/成交日期、分数、价格、持有天数和已实现收益，并复用正负色。**

- [ ] **Step 6: 运行前端合同测试与构建。**

Run: `cd frontend && npm run test:chart && npm run build`

Expected: PASS；仅允许保留既有 bundle 体积警告。

- [ ] **Step 7: 提交该任务。**

Run: `git add frontend/src/App.vue frontend/src/style.css frontend/tests/chart-layout.test.mjs && git commit -m "feat: display score strategy backtest"`

### Task 5: 本地真实数据验证

**Files:**
- Verify: `backend/app/strategy_backtest.py`
- Verify: `http://127.0.0.1:5174/`

- [ ] **Step 1: 请求沪深 300 接口，确认有配置、汇总、基准、净值点和交易记录，且每笔成交日晚于信号日。**

Run: `curl -sS http://127.0.0.1:8001/api/indices/000300/strategy-backtest`

Expected: `code` 为 `000300`，每笔 `trade_date` 严格晚于 `signal_date`。

- [ ] **Step 2: 页面展开“策略回测”，确认指标、两条净值线和交易表显示；切换指数确认内容更新。**

- [ ] **Step 3: 执行最终回归和格式检查。**

Run: `PYTHONPATH=backend python3 -m unittest discover -s backend/tests -v && cd frontend && npm run test:chart && npm run build && git diff --check`

Expected: 全部通过；仅可保留既有 bundle 体积警告。

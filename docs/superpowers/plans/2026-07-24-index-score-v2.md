# 指数评分 V2 实施计划

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 将指数评分改为去重后的五因子 100 分模型，并让同步任务覆盖保存 V2 历史快照。

**Architecture:** `backend/app/scoring.py` 保持纯函数评分入口，内部计算 MA5/10/20/60、MACD、RSI 和 ATR14；评分结果只返回趋势、入场位置、动量、量价、风险过滤五项。`persist_score_history` 沿用按指数和日期的 upsert，在同步行情时以新结果覆盖原有快照，无须改变前端接口。

**Tech Stack:** Python 3、FastAPI、SQLAlchemy、SQLite、unittest。

---

### Task 1: 固化 V2 评分合同

**Files:**
- Modify: `backend/tests/test_scoring.py`
- Modify: `backend/tests/test_score_api.py`
- Modify: `backend/tests/test_score_persistence.py`

- [x] **Step 1: 写入 V2 权重、MA60 最小样本量、空头上限和五因子历史快照的测试。**

- [x] **Step 2: 运行红灯验证。**

Run: `PYTHONPATH=backend python3 -m unittest discover -s backend/tests -v`

Expected: 评分 V2 测试失败；当前 V1 返回六个因子、从第 26 根开始评分且不会限制空头总分。

### Task 2: 实现去重后的五因子评分

**Files:**
- Modify: `backend/app/scoring.py`
- Test: `backend/tests/test_scoring.py`

- [ ] **Step 1: 将最少数据设为 60 根，并计算 MA60 与 14 日 ATR。**

`calculate_index_score` 应在少于 60 根数据时返回 `available=False`，并基于 OHLC 计算 ATR 百分比；缺失 high/low 时以 close 的相邻波动作为保守替代。

- [ ] **Step 2: 改为以下固定顺序的因子。**

```python
[("trend", 35), ("entry", 20), ("momentum", 20), ("volume", 10), ("risk", 15)]
```

趋势使用 MA5/10/20 排列、MA60 相对位置和 MA20/60 斜率；入场位置合并 MA5 乖离与 MA5/10 支撑；动量合并 MACD 与 RSI 且不让空头超卖独自给高分；量价使用近 20 日量能基准；风险项使用 MA20/60 与 ATR 百分比。

- [ ] **Step 3: 在总分映射前执行硬上限。**

```python
if ma5 <= ma10 <= ma20:
    total_score = min(total_score, 59)
if close < ma20 and close < ma60 and macd_bearish:
    total_score = min(total_score, 39)
```

- [ ] **Step 4: 执行评分与完整后端测试。**

Run: `PYTHONPATH=backend python3 -m unittest discover -s backend/tests -v`

Expected: 19 个测试通过，且空头结构不会产生买入动作。

### Task 3: 让接口合同反映 V2

**Files:**
- Modify: `backend/tests/test_score_api.py`
- Test: `backend/tests/test_score_api.py`

- [ ] **Step 1: 将实时评分接口的因子数量断言从 6 改为 5。**

```python
self.assertEqual(len(response.factors), 5)
```

- [ ] **Step 2: 单独运行接口测试。**

Run: `PYTHONPATH=backend python3 -m unittest backend/tests/test_score_api.py -v`

Expected: PASS。

### Task 4: 覆盖本地历史快照并验证前端构建

**Files:**
- Runtime data: `ai_trade.db`
- Verify: `frontend/tests/chart-layout.test.mjs`

- [ ] **Step 1: 调用本地同步任务，使每个指数的已有快照被 V2 五因子结果覆盖。**

Run: `curl -sS -X POST http://127.0.0.1:8001/api/jobs/sync`

- [ ] **Step 2: 读取 SQLite 中的快照与最新 `factors_json`，确认仍覆盖 8 个指数且内容为五个因子。**

Run: `sqlite3 ai_trade.db "select count(*), count(distinct index_id) from index_score_snapshots;"`

- [ ] **Step 3: 执行前端静态合同测试与生产构建。**

Run: `cd frontend && npm run test:chart && npm run build`

Expected: PASS；右侧历史评分卡可直接展示 V2 的五项结果。

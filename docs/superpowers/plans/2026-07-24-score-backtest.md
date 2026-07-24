# V2 评分有效性回测 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 汇总 V2 历史评分的后续表现，在页面展示评分段的收益、胜率和回撤以校准模型。

**Architecture:** 后端纯函数以评分快照和同指数日线为输入，按固定四个评分段计算完整未来 20 日窗口的统计结果；FastAPI 提供一个只读聚合接口。前端在加载指数数据时并行获取回测数据，并在右侧评分卡下方渲染紧凑的全市场回测表。

**Tech Stack:** Python 3、FastAPI、SQLAlchemy、Pydantic、Vue 3、Node assert、Vite。

---

### Task 1: 回测计算的失败测试

**Files:**
- Create: `backend/tests/test_score_backtest.py`
- Test: `backend/tests/test_score_backtest.py`

- [ ] **Step 1: 构造两个指数的 21 根日线及四个评分快照，断言分数段、5/10/20 日收益、胜率、最大回撤和不完整窗口排除。**

```python
result = calculate_score_backtest(snapshots, bars_by_index)
high = next(item for item in result["bands"] if item["key"] == "80-100")
self.assertEqual(high["sample_count"], 1)
self.assertAlmostEqual(high["average_return_5"], 0.05)
self.assertAlmostEqual(high["average_return_20"], 0.20)
self.assertEqual(high["win_rate_20"], 1.0)
self.assertAlmostEqual(high["max_drawdown_20"], -0.10)
```

- [ ] **Step 2: 运行测试确认红灯。**

Run: `PYTHONPATH=backend python3 -m unittest backend/tests/test_score_backtest.py -v`

Expected: 因缺少 `app.score_backtest` 模块而失败。

### Task 2: 实现无前视偏差的聚合计算

**Files:**
- Create: `backend/app/score_backtest.py`
- Test: `backend/tests/test_score_backtest.py`

- [ ] **Step 1: 定义 0–39、40–59、60–79、80–100 的分段和完整 20 日窗口筛选。**

- [ ] **Step 2: 对每条评分记录使用后续第 5、10、20 日收盘价计算收益；使用后续 20 日最低收盘价计算最大回撤。**

- [ ] **Step 3: 按分数段汇总样本数、平均收益、20 日胜率和平均最大回撤，并返回样本日期范围。**

- [ ] **Step 4: 重跑测试确认绿灯。**

Run: `PYTHONPATH=backend python3 -m unittest backend/tests/test_score_backtest.py -v`

Expected: PASS。

### Task 3: 回测接口合同

**Files:**
- Modify: `backend/app/schemas.py`
- Modify: `backend/app/main.py`
- Modify: `backend/tests/test_score_api.py`

- [ ] **Step 1: 写入 `/api/score-backtest` 的响应断言，验证 V2 标识和四个分段。**

- [ ] **Step 2: 增加 Pydantic 响应模型和只读端点；读取已启用指数的日线与评分快照并调用纯函数。**

- [ ] **Step 3: 运行接口与全量后端测试。**

Run: `PYTHONPATH=backend python3 -m unittest discover -s backend/tests -v`

Expected: PASS。

### Task 4: 评分有效性面板

**Files:**
- Modify: `frontend/src/App.vue`
- Modify: `frontend/src/style.css`
- Modify: `frontend/tests/chart-layout.test.mjs`

- [ ] **Step 1: 写入评分有效性接口、面板文案和样本不足状态的失败静态合同。**

- [ ] **Step 2: 增加回测 TypeScript 类型与加载状态；在初始数据加载中并行请求 `/api/score-backtest`。**

- [ ] **Step 3: 在右侧评分卡下方渲染全市场 V2 面板，展示样本、5/10/20 日收益、20 日胜率及最大回撤，并按正负值着色。**

- [ ] **Step 4: 运行前端测试和生产构建。**

Run: `cd frontend && npm run test:chart && npm run build`

Expected: PASS。

### Task 5: 本地回归验证

**Files:**
- Verify: `http://127.0.0.1:5174/`

- [ ] **Step 1: 检查右侧评分卡下方显示“评分有效性”“全市场 · V2 · 历史回测”和四个评分段。**

- [ ] **Step 2: 确认当前服务返回的样本数与数据库快照一致，且最后 20 个交易日未参与统计。**

- [ ] **Step 3: 检查小宽度下表格可以滚动或压缩而不撑出页面。**

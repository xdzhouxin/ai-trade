# V2 评分模型诊断 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 诊断五个 V2 因子的预测贡献，并按 MA60 与 ATR 环境检验高分信号的稳健性。

**Architecture:** 扩展现有纯回测函数：从评分 JSON 解析五因子，使用因子分数百分比分高低组；从评分日及其之前的日线计算 MA60/ATR14 环境。接口返回新增诊断字段，Vue 在既有回测面板下以折叠表格呈现。

**Tech Stack:** Python 3、FastAPI、SQLAlchemy、Pydantic、Vue 3、Node assert、Vite。

---

### Task 1: 诊断计算测试与实现

**Files:**
- Modify: `backend/tests/test_score_backtest.py`
- Modify: `backend/app/score_backtest.py`

- [ ] **Step 1: 写入含五因子 JSON、MA60 上下及 ATR 高低的失败测试，断言高低分边界、收益差、四种环境和不完整未来窗口排除。**
- [ ] **Step 2: 实现因子 JSON 解析、高分大于等于 80%、低分小于 40% 的汇总。**
- [ ] **Step 3: 实现 MA60/ATR14 环境分类，并汇总高分（大于等于 80）与非高分组的 20 日收益和胜率。**
- [ ] **Step 4: 运行单测确认通过。**

Run: `PYTHONPATH=backend python3 -m unittest backend/tests/test_score_backtest.py -v`

### Task 2: 扩展接口合同

**Files:**
- Modify: `backend/app/schemas.py`
- Modify: `backend/tests/test_score_api.py`

- [ ] **Step 1: 在响应模型中增加因子诊断和环境诊断。**
- [ ] **Step 2: 断言接口返回五个因子及环境诊断记录。**
- [ ] **Step 3: 运行完整后端测试。**

Run: `PYTHONPATH=backend python3 -m unittest discover -s backend/tests -v`

### Task 3: 模型诊断折叠面板

**Files:**
- Modify: `frontend/src/App.vue`
- Modify: `frontend/src/style.css`
- Modify: `frontend/tests/chart-layout.test.mjs`

- [ ] **Step 1: 写入模型诊断、因子贡献、环境分层、折叠交互的失败静态合同。**
- [ ] **Step 2: 扩展回测类型，渲染两张诊断表和空状态。**
- [ ] **Step 3: 添加紧凑的可横向滚动表格样式。**
- [ ] **Step 4: 运行前端测试及构建。**

Run: `cd frontend && npm run test:chart && npm run build`

### Task 4: 本地验证

**Files:**
- Verify: `http://127.0.0.1:5174/`

- [ ] **Step 1: 确认模型诊断默认折叠且可展开。**
- [ ] **Step 2: 核验五个因子与四种环境的实际样本和指标。**
- [ ] **Step 3: 核验窄屏表格不撑出页面。**

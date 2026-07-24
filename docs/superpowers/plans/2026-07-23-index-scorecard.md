# Index Scorecard Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Provide a server-calculated 100-point scorecard for the currently selected index.

**Architecture:** A focused backend scorer calculates latest daily-bar factors and exposes them through one read-only endpoint. Vue requests the score alongside bars and renders it in the existing right column.

**Tech Stack:** Python/FastAPI/SQLAlchemy, Vue 3/TypeScript, Node assert tests.

---

### Task 1: Backend scoring contract

**Files:**
- Create: `backend/app/scoring.py`
- Create: `backend/tests/test_scoring.py`

- [ ] Write tests for the six factor maximums, score bands, and insufficient history.
- [ ] Run `PYTHONPATH=backend python3 -m unittest backend/tests/test_scoring.py -v` and observe missing-module failure.
- [ ] Implement the pure scorer with the agreed score bands.
- [ ] Re-run the test command and observe all tests pass.

### Task 2: Score API

**Files:**
- Modify: `backend/app/schemas.py`
- Modify: `backend/app/main.py`
- Modify: `backend/tests/test_services.py`

- [ ] Test score response construction from stored bars.
- [ ] Add response schemas and `GET /api/indices/{code}/score`.
- [ ] Run all backend tests.

### Task 3: Right-side scorecard

**Files:**
- Modify: `frontend/src/App.vue`
- Modify: `frontend/src/style.css`
- Modify: `frontend/tests/chart-layout.test.mjs`

- [ ] Add a failing static contract for the score endpoint and scorecard text.
- [ ] Request score data with bars and replace screening panels with the scorecard.
- [ ] Add compact scorecard styles and loading/error states.
- [ ] Run `npm run test:chart` and `npm run build` from `frontend`.

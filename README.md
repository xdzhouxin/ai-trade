# AI Trade Assistant

量化交易研究台：采集指数日线数据，展示 K 线、均线、成交量、MACD、KDJ 与历史评分，并提供指数评分、评分有效性诊断、策略回测和多版本评分模型对比。

## 功能

- **指数行情**：同步主要指数日线数据，支持日 K / 周 K / 月 K 切换、均线选择、悬浮联动查看关键价格指标。
- **技术指标**：展示成交量、MACD、KDJ，并在副图中支持历史评分曲线。
- **评分模型**：支持 V2 / V3 多版本评分模型，按 `algorithm_version` 持久化每日评分快照，便于横向比较和回溯验证。
- **评分有效性**：按评分区间统计未来 5 / 10 / 20 日表现、胜率、最大回撤，并输出因子与市场状态诊断。
- **策略回测**：策略回测以大弹窗打开，支持开始日期、结束日期、初始资金、手续费率、滑点率配置；展示原策略、仓位策略与买入持有基准净值曲线。
- **颜色规范**：收益、K 线与交易表现统一采用红涨绿跌。

## 评分模型

当前后端内置两个评分版本：

- `v2`：原五因子模型，覆盖趋势、入场位置、动量、量价和风险过滤。
- `v3`：趋势增强仓位版，提高趋势与风险项权重，降低追涨型动量事件权重，并优化中低分段仓位映射。

同步行情时会为所有支持的评分模型生成并保存历史评分。新增评分模型时，需要在 `backend/app/scoring.py` 中扩展模型版本与评分逻辑，历史评分表会按 `index_id + trade_date + algorithm_version` 去重保存。

前端通过 `GET /api/score-models` 获取可用模型列表，评分卡、历史评分、评分有效性和策略回测都会随当前选中版本联动刷新。

## 启动

### 本地分别启动

后端默认使用项目根目录下的 SQLite 数据库 `ai_trade.db`：

```bash
pip3 install -r backend/requirements.txt
PYTHONPATH=backend python3 -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

默认历史起始日为 `2011-01-01`。如果数据库中已有较短历史，点击“同步行情”会自动回补到该日期；可通过环境变量 `HISTORY_START_DATE` 调整。

另开一个终端启动前端：

```bash
cd frontend
npm install
npm run dev -- --host 127.0.0.1 --port 5173
```

访问 <http://127.0.0.1:5173>。前端开发服务器会把 `/api` 请求代理到后端 `8000` 端口。

如果后端运行在其他端口，可通过环境变量覆盖代理目标：

```bash
cd frontend
VITE_BACKEND_PROXY_TARGET=http://127.0.0.1:8001 npm run dev -- --host 127.0.0.1 --port 5174
```

### Docker Compose

需要 Docker 与 Docker Compose：

```bash
docker compose up --build
```

打开 <http://localhost:8080>，API 健康检查地址为 <http://localhost:8000/health>。

首次启动后，在页面点击“同步行情”，再点击“运行分析”。AkShare 的外部接口可能因网络或数据源限制失败，失败状态会显示在页面顶部。

## 本地规则测试

核心规则使用 Python 标准库测试，可在未安装第三方依赖的环境运行：

```bash
PYTHONPATH=backend python3 -m unittest discover -s backend/tests -v
```

完整后端依赖由 `backend/requirements.txt` 提供，容器构建时安装。

前端图表与构建验证：

```bash
cd frontend
npm run test:chart
npm run build
```

## API

- `GET /api/indices`
- `GET /api/indices/{code}/bars`
- `GET /api/indices/{code}/indicators`
- `GET /api/score-models`
- `GET /api/indices/{code}/score?algorithm_version=v3`
- `GET /api/indices/{code}/score/history?algorithm_version=v3`
- `GET /api/score-backtest?algorithm_version=v3`
- `GET /api/indices/{code}/strategy-backtest?algorithm_version=v3&start_date=2019-01-01&end_date=2026-07-24`
- `GET /api/screenings`
- `POST /api/jobs/sync`
- `POST /api/jobs/analyze`
- `GET /api/jobs/{id}`

当前项目仅处理指数历史数据，使用不复权指数价格，不直接连接券商或执行真实交易。评分与回测结果仅用于研究参考，不构成投资建议。

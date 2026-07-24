# AI Trade Assistant

量化交易研究台 MVP：采集指数日线数据，展示 K 线、成交量和 MACD，并执行水上金叉与 30 日强势筛选。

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

## API

- `GET /api/indices`
- `GET /api/indices/{code}/bars`
- `GET /api/indices/{code}/indicators`
- `GET /api/indices/{code}/score`
- `GET /api/screenings`
- `POST /api/jobs/sync`
- `POST /api/jobs/analyze`
- `GET /api/jobs/{id}`

MVP 仅处理日线数据，使用不复权指数收盘价，不直接连接券商或执行交易。

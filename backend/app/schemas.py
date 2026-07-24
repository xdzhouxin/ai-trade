from __future__ import annotations

from datetime import date, datetime
from typing import Any, Optional

from pydantic import BaseModel


class IndexResponse(BaseModel):
    code: str
    name: str
    market: str
    latest_date: Optional[date] = None
    latest_close: Optional[float] = None


class BarResponse(BaseModel):
    date: date
    open: float
    high: float
    low: float
    close: float
    volume: Optional[float] = None
    amount: Optional[float] = None


class IndicatorResponse(BaseModel):
    date: date
    dif: float
    dea: float
    histogram: float


class ScoreFactorResponse(BaseModel):
    key: str
    name: str
    score: int
    max_score: int
    detail: str


class ScoreModelResponse(BaseModel):
    version: str
    label: str
    description: str
    is_default: bool = False


class IndexScoreResponse(BaseModel):
    code: str
    name: str
    algorithm_version: str = "v2"
    score_date: Optional[date] = None
    available: bool
    total_score: Optional[int] = None
    action: Optional[str] = None
    conclusion: Optional[str] = None
    factors: list[ScoreFactorResponse] = []
    message: Optional[str] = None


class ScoreHistoryItemResponse(BaseModel):
    date: date
    algorithm_version: str = "v2"
    available: bool
    total_score: int
    action: str
    conclusion: str
    factors: list[ScoreFactorResponse] = []


class IndexScoreHistoryResponse(BaseModel):
    code: str
    name: str
    algorithm_version: str = "v2"
    items: list[ScoreHistoryItemResponse] = []


class ScoreBacktestBandResponse(BaseModel):
    key: str
    label: str
    min_score: int
    max_score: int
    sample_count: int
    average_return_5: Optional[float] = None
    average_return_10: Optional[float] = None
    average_return_20: Optional[float] = None
    win_rate_20: Optional[float] = None
    average_max_drawdown_20: Optional[float] = None


class ScoreFactorDiagnosticResponse(BaseModel):
    key: str
    name: str
    high_sample_count: int
    low_sample_count: int
    high_average_return_20: Optional[float] = None
    low_average_return_20: Optional[float] = None
    return_difference_20: Optional[float] = None


class ScoreRegimeDiagnosticResponse(BaseModel):
    key: str
    label: str
    high_score_sample_count: int
    other_sample_count: int
    high_score_average_return_20: Optional[float] = None
    other_average_return_20: Optional[float] = None
    high_score_win_rate_20: Optional[float] = None
    other_win_rate_20: Optional[float] = None


class ScoreBacktestResponse(BaseModel):
    algorithm_version: str
    holding_days: int
    sample_start_date: Optional[date] = None
    sample_end_date: Optional[date] = None
    bands: list[ScoreBacktestBandResponse]
    factor_diagnostics: list[ScoreFactorDiagnosticResponse]
    regime_diagnostics: list[ScoreRegimeDiagnosticResponse]


class StrategyBacktestRulesResponse(BaseModel):
    version: str
    buy_score_gte: int
    sell_score_lte: int
    execution: str
    position: str
    final_valuation: str


class StrategyBacktestConfigResponse(BaseModel):
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    requested_start_date: Optional[date] = None
    requested_end_date: Optional[date] = None
    initial_cash: float
    fee_rate: float
    slippage_rate: float
    rules: StrategyBacktestRulesResponse


class StrategyBacktestSummaryResponse(BaseModel):
    ending_equity: Optional[float] = None
    total_return: Optional[float] = None
    annualized_return: Optional[float] = None
    max_drawdown: Optional[float] = None
    trade_count: int
    win_rate: Optional[float] = None
    average_holding_days: Optional[float] = None


class StrategyAllocationSummaryResponse(BaseModel):
    ending_equity: float
    total_return: float
    annualized_return: Optional[float] = None
    max_drawdown: Optional[float] = None
    rebalance_count: int
    average_exposure: Optional[float] = None


class StrategyBacktestBenchmarkResponse(BaseModel):
    ending_equity: float
    total_return: float
    annualized_return: Optional[float] = None
    max_drawdown: Optional[float] = None


class StrategyBacktestEquityPointResponse(BaseModel):
    date: date
    equity: float
    allocation_equity: Optional[float] = None
    allocation_position_ratio: Optional[float] = None
    benchmark_equity: Optional[float] = None
    positioned: bool


class StrategyBacktestTradeResponse(BaseModel):
    side: str
    signal_date: date
    trade_date: date
    score: int
    price: float
    units: float
    cash_after: float
    holding_days: Optional[int] = None
    realized_return: Optional[float] = None


class IndexStrategyBacktestResponse(BaseModel):
    code: str
    name: str
    algorithm_version: str = "v2"
    config: StrategyBacktestConfigResponse
    summary: StrategyBacktestSummaryResponse
    allocation_summary: Optional[StrategyAllocationSummaryResponse] = None
    benchmark: Optional[StrategyBacktestBenchmarkResponse] = None
    equity_curve: list[StrategyBacktestEquityPointResponse] = []
    trades: list[StrategyBacktestTradeResponse] = []
    message: Optional[str] = None


class JobResponse(BaseModel):
    id: int
    kind: str
    status: str
    processed_count: int
    error_message: Optional[str] = None
    started_at: datetime
    finished_at: Optional[datetime] = None

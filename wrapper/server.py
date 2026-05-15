"""
TradingAgents HTTP wrapper — exposes TradingAgentsGraph.propagate() as an HTTP API.
"""
import os
import logging
from datetime import datetime, date
from typing import Optional

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from tradingagents.graph.trading_graph import TradingAgentsGraph
from tradingagents.default_config import DEFAULT_CONFIG

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
log = logging.getLogger("trading-agents-api")

app = FastAPI(
    title="TradingAgents API",
    description=(
        "Multi-agent LLM trading analysis. **Not financial advice — see expert-rolodex-builder.** "
        "Wraps TauricResearch/TradingAgents."
    ),
)

# Build config from env
config = DEFAULT_CONFIG.copy()
config["llm_provider"] = os.environ.get("TA_LLM_PROVIDER", "anthropic")
config["deep_think_llm"] = os.environ.get("TA_DEEP_THINK_LLM", "claude-sonnet-4-5")
config["quick_think_llm"] = os.environ.get("TA_QUICK_THINK_LLM", "claude-haiku-4-5")
config["max_debate_rounds"] = int(os.environ.get("TA_MAX_DEBATE_ROUNDS", "1"))
config["max_risk_discuss_rounds"] = int(os.environ.get("TA_MAX_RISK_ROUNDS", "1"))

log.info("config: provider=%s deep=%s quick=%s rounds=%s",
         config["llm_provider"], config["deep_think_llm"], config["quick_think_llm"], config["max_debate_rounds"])

# Lazy-init the graph (first request triggers build)
_graph: Optional[TradingAgentsGraph] = None


def get_graph() -> TradingAgentsGraph:
    global _graph
    if _graph is None:
        log.info("initializing TradingAgentsGraph...")
        _graph = TradingAgentsGraph(debug=False, config=config)
        log.info("graph ready")
    return _graph


class AnalyzeRequest(BaseModel):
    ticker: str = Field(..., description="Ticker symbol, e.g. AAPL")
    analysis_date: Optional[str] = Field(None, description="ISO date for analysis, defaults to today")


class AnalyzeResponse(BaseModel):
    ticker: str
    analysis_date: str
    decision: dict
    disclaimer: str = (
        "TradingAgents output is research framework only, NOT financial / investment advice. "
        "Validate with licensed fiduciary advisor via expert-rolodex-builder before acting."
    )


@app.get("/health")
def health():
    return {"status": "ok", "provider": config["llm_provider"], "deep_model": config["deep_think_llm"]}


@app.get("/")
def root():
    return {
        "service": "trading-agents-api",
        "endpoints": ["/health", "/analyze (POST)", "/config"],
        "disclaimer": "Not financial advice. See expert-rolodex-builder skill for licensed professionals.",
    }


@app.get("/config")
def get_config():
    return {
        "llm_provider": config["llm_provider"],
        "deep_think_llm": config["deep_think_llm"],
        "quick_think_llm": config["quick_think_llm"],
        "max_debate_rounds": config["max_debate_rounds"],
    }


@app.post("/analyze", response_model=AnalyzeResponse)
def analyze(req: AnalyzeRequest):
    ticker = req.ticker.upper().strip()
    if not ticker or len(ticker) > 10:
        raise HTTPException(status_code=400, detail="invalid ticker")

    analysis_date = req.analysis_date or date.today().isoformat()
    try:
        datetime.fromisoformat(analysis_date)
    except ValueError:
        raise HTTPException(status_code=400, detail="invalid analysis_date (use ISO format YYYY-MM-DD)")

    try:
        graph = get_graph()
        log.info("propagating ticker=%s date=%s", ticker, analysis_date)
        _, decision = graph.propagate(ticker, analysis_date)
        return AnalyzeResponse(ticker=ticker, analysis_date=analysis_date, decision=decision if isinstance(decision, dict) else {"raw": str(decision)})
    except Exception as e:
        log.exception("propagate failed")
        raise HTTPException(status_code=500, detail=f"analysis failed: {type(e).__name__}: {e}")

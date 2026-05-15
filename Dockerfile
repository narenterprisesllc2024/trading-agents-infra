# TradingAgents service-mode container — wraps TauricResearch/TradingAgents with FastAPI
FROM python:3.13-slim-bookworm

ENV PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    TA_HOME=/home/appuser/.tradingagents

WORKDIR /app

# system deps
RUN apt-get update && apt-get install -y --no-install-recommends \
        git ca-certificates curl \
    && rm -rf /var/lib/apt/lists/*

# clone TradingAgents
RUN git clone --depth 1 https://github.com/TauricResearch/TradingAgents.git /app/src
WORKDIR /app/src

# install TradingAgents + FastAPI deps
RUN pip install --upgrade pip && pip install . && pip install fastapi uvicorn[standard]

# copy in the HTTP wrapper
COPY wrapper /app/wrapper

# non-root user
RUN useradd -m -u 1000 appuser && mkdir -p /home/appuser/.tradingagents && chown -R appuser:appuser /home/appuser /app
USER appuser

EXPOSE 8080
WORKDIR /app/wrapper
CMD ["uvicorn", "server:app", "--host", "0.0.0.0", "--port", "8080"]

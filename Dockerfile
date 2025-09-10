# Minimal, fast image
FROM python:3.11-slim

# Avoid Python buffering so logs stream
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

# (Optional) set TZ if you care about RTH interpretation/logs
ENV TZ=America/Los_Angeles

WORKDIR /app

# System deps kept tiny; tzdata useful for timezones
RUN apt-get update && apt-get install -y --no-install-recommends tzdata \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app.py .

# Sensible defaults (override at runtime)
ENV IB_HOST=host.docker.internal \
    IB_PORT=7497 \
    IB_CLIENT_ID=1 \
    SYMBOL=AAPL \
    EXCHANGE=SMART \
    CURRENCY=USD \
    PRIMARY_EXCHANGE=NASDAQ \
    HIST_DURATION="1 D" \
    HIST_BAR_SIZE="5 mins" \
    HIST_WHAT=TRADES \
    HIST_USE_RTH=1 \
    MARKET_DATA_TYPE=1

CMD ["python", "-u", "app.py"]

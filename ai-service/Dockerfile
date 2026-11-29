FROM python:3.12-slim

WORKDIR /app

# Install dependencies first (Docker layer cache)
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Every top-level module: a list by name went stale twice (drafting.py, metric_baseline.py), and the
# service then failed at import.
COPY *.py ./

# The demo-shop recordings, for running evaluation and the offline tools inside the image
COPY data/ ./data/

EXPOSE 8000

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]

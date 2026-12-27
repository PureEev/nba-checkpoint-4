FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && useradd --create-home nba
COPY src src
COPY migrations migrations
COPY alembic.ini .
COPY data/processed/nba_baseline.joblib data/processed/
USER nba
CMD ["uvicorn", "src.api:app", "--host", "0.0.0.0", "--port", "8000"]

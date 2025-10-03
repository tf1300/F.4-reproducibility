FROM python:3.10-slim
RUN apt-get update && apt-get install -y curl && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY thesis/oracle/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY thesis/oracle/oracle_api.py .
COPY thesis/oracle/start.sh .
CMD ["uvicorn", "oracle_api:app", "--host", "0.0.0.0", "--port", "8000"]
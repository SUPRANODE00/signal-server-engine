FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY api/ ./api/
COPY registry/ ./registry/
RUN mkdir -p logs
EXPOSE 8090
# Render/Fly inject $PORT; default to 8090 locally.
CMD ["sh", "-c", "uvicorn api.daemon_server:app --host 0.0.0.0 --port ${PORT:-8090}"]

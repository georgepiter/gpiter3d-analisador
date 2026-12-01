FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PITER_DATA_DIR=/data PITER_ENV=production
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && useradd --create-home --uid 10001 piter && mkdir /data && chown piter:piter /data
COPY analyzer.py server.py store.py worker.py jobs.py app.js beta.js index.html style.css beta.css exemplo.3mf ./
USER piter
VOLUME ["/data"]
EXPOSE 8000
CMD ["uvicorn", "server:create_app", "--factory", "--host", "0.0.0.0", "--port", "8000", "--workers", "1", "--no-proxy-headers"]

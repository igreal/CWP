# Multi-arquitectura (ARM64 en el ZGX / GB10, amd64 en CI).
# PostgreSQL vía psycopg (wheel binaria): sin ODBC ni repos de Microsoft.
FROM python:3.11-slim-bookworm

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends curl \
    catdoc \
    && rm -rf /var/lib/apt/lists/*

COPY backend/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY VERSION .
COPY backend/ .

RUN chmod +x /app/entrypoint.sh && sed -i 's/\r$//' /app/entrypoint.sh \
    && mkdir -p /data/cwp

EXPOSE 8000
ENTRYPOINT ["bash", "/app/entrypoint.sh"]

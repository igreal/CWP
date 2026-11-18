# Servidores MCP de CWP (multi-arquitectura: ARM64 en el ZGX).
FROM python:3.12-slim-bookworm

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY shared ./shared
COPY servers ./servers

ENV MCP_HOST=0.0.0.0
ENV PYTHONUNBUFFERED=1

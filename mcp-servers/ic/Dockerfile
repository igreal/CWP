# Contexto de build: mcp-servers/ (para incluir shared/tenant_ctx.py oficial de CWP)
FROM python:3.12-slim
WORKDIR /app
COPY ic/requirements.txt /tmp/req.txt
RUN pip install --no-cache-dir -r /tmp/req.txt
COPY shared /app/shared
COPY ic/icshared /app/icshared
COPY ic/icservers /app/icservers
COPY ic/templates /app/templates
COPY ic/defaults /app/defaults
COPY ic/tests /app/tests
ENV PYTHONPATH=/app IC_DATA_ROOT=/data/ic MCP_TRANSPORT=sse
ENV SERVER=ic_grafo
CMD ["sh", "-c", "exec python -m icservers.${SERVER}"]

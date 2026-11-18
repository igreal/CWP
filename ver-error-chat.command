#!/bin/bash
# Guarda en error-chat.txt las trazas de error del backend de los últimos 30 minutos.
cd "$(dirname "$0")"
docker compose --env-file .env.mac -f docker-compose.yml -f docker-compose.mac.yml logs --since 30m --no-color backend worker 2>&1 \
  | grep -v "GET /health\|GET /api/bandeja\|Validación SSL" \
  | grep -n -i -A60 "traceback\|Fallo en stream\|psycopg\|rolled back\|Error" | head -400 > error-chat.txt
echo "Listo: error-chat.txt ($(wc -l < error-chat.txt) líneas)"

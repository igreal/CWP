#!/bin/bash
# Reconstruye el backend con pydantic < 2.14 (compatibilidad con mcp 1.6) y vuelve a cargar
# Subacuático para que CWP descubra las tools de los 11 conectores.
cd "$(dirname "$0")"
set -e
LOG="reparar-mcp-$(date +%Y%m%d-%H%M%S).log"
{
  docker compose --env-file .env.mac -f docker-compose.yml -f docker-compose.mac.yml build --no-cache backend
  ./cwp-mac.sh up
  docker compose --env-file .env.mac -f docker-compose.yml -f docker-compose.mac.yml exec -T backend \
    python -c "import pydantic, mcp.client.sse; print('pydantic', pydantic.VERSION, '· cliente MCP OK')"
  echo ORG-SUBACUATICO | ./cwp-mac.sh cargar paquetes/subacuatico-afiliados apply
} 2>&1 | tee "$LOG"
echo "Registro en $LOG · puedes cerrar esta ventana."

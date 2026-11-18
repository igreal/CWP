#!/bin/bash
# Lánzalo MIENTRAS la consola está guardando (antes de que salte el timeout de 30 s).
# Vuelca dónde está parado cada worker del backend (py-spy), Postgres y el proxy. Solo lectura.
cd "$(dirname "$0")"
dc() { docker compose --env-file .env.mac -f docker-compose.yml -f docker-compose.mac.yml "$@"; }
OUT=diagnostico-colgado.txt
{
  echo "== $(date)"
  echo "== Postgres (todo lo que no está ocioso, incluidas transacciones abiertas)"
  dc exec -T postgres sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -x -c "select pid, state, now()-xact_start as en_transaccion, now()-query_start as en_consulta, wait_event_type, wait_event, left(query, 300) as consulta from pg_stat_activity where datname = current_database() and pid <> pg_backend_pid() and state <> '\''idle'\'';" -c "select l.pid, l.mode, l.granted, c.relname from pg_locks l left join pg_class c on c.oid = l.relation where not l.granted;"'
  echo "== Procesos del backend"
  dc exec -T backend sh -c 'for d in /proc/[0-9]*; do c=$(tr "\0" " " < $d/cmdline 2>/dev/null); [ -n "$c" ] && echo "${d#/proc/} $c"; done'
  echo "== Pilas de los workers del backend (py-spy)"
  dc exec -T -u 0 backend sh -c 'command -v py-spy >/dev/null || pip install -q py-spy >/dev/null 2>&1; for d in /proc/[0-9]*; do p=${d#/proc/}; tr "\0" " " < $d/cmdline 2>/dev/null | grep -q "gunicorn" || continue; echo "--- pid $p"; py-spy dump --pid $p 2>&1 | head -120; done'
  echo "== Backend: errores, timeouts y escrituras (20 min)"
  dc logs --since 20m --no-color backend 2>&1 | grep -iE "timeout|error|traceback|exception|PATCH|PUT|POST|Booting|Worker" | tail -80
  echo "== Proxy de la consola (peticiones que no son GET, 15 min)"
  dc logs --since 15m --no-color frontend 2>&1 | grep -vE '"GET ' | tail -40
  echo "== Backend (5 min)"
  dc logs --since 5m --no-color backend 2>&1 | grep -v "GET /health\|Validación SSL" | tail -60
} > "$OUT" 2>&1
echo "Listo: $OUT"

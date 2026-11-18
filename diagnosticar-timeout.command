#!/bin/bash
# Recoge en diagnostico-timeout.txt lo necesario para ver por qué la API tarda > 30 s. Solo lectura.
cd "$(dirname "$0")"
dc() { docker compose --env-file .env.mac -f docker-compose.yml -f docker-compose.mac.yml "$@"; }
{
  echo "== $(date) · $(git log -1 --oneline) · VERSION $(cat VERSION)"
  echo "== contenedores"; dc ps -a
  echo "== sesiones de Postgres activas y bloqueos"
  dc exec -T postgres sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c "select pid, state, now()-xact_start as en_transaccion, now()-query_start as en_consulta, wait_event_type, wait_event, left(regexp_replace(query, E'\''\\s+'\'', '\'' '\'', '\''g'\''), 160) as consulta from pg_stat_activity where datname = current_database() and state <> '\''idle'\'' order by xact_start;" -c "select l.pid, l.mode, l.granted, c.relname from pg_locks l left join pg_class c on c.oid = l.relation where not l.granted;"'
  echo "== backend (15 min)"; dc logs --since 15m --no-color backend 2>&1 | tail -150
  echo "== worker (15 min)"; dc logs --since 15m --no-color worker 2>&1 | tail -60
} > diagnostico-timeout.txt 2>&1
echo "Listo: diagnostico-timeout.txt"

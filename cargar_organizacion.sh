#!/usr/bin/env bash
# Carga en CWP un paquete de organización (kit con cwp_load.py + paquete/ + config.yaml).
#
#   ./cargar_organizacion.sh plan    [kit]   # qué se borra y qué se carga (no cambia nada)
#   ./cargar_organizacion.sh ensayo  [kit]   # carga completa y revierte al final
#   ./cargar_organizacion.sh apply   [kit]   # copia de seguridad + sustitución + verificación
#   ./cargar_organizacion.sh restore <backups/cwp-AAAAMMDD-HHMMSS>   # vuelve a la copia
#
# kit por defecto: paquetes/subacuatico
# `apply` SUSTITUYE organigrama, procesos, agentes (con su historial), skills y conectores MCP
# (salvo utils). Usuarios, roles, auditoría y consumo LLM se conservan.
#
# En el Mac se usa a través de ./cwp-mac.sh cargar (fija CWP_COMPOSE y CWP_ENV_FILE).
set -euo pipefail
cd "$(dirname "$0")"

# Comando de compose y fichero de entorno (ZGX por defecto; el Mac los sobrescribe)
read -r -a DC <<< "${CWP_COMPOSE:-docker compose}"
ENV_FILE="${CWP_ENV_FILE:-.env}"

MODO="${1:-plan}"
ARG="${2:-paquetes/subacuatico}"

running() { "${DC[@]}" ps --status running -q "$1" 2>/dev/null | grep -q .; }

if [ "$MODO" = "restore" ]; then
  BASE="${ARG%.sql}"; BASE="${BASE%-ficheros.tgz}"
  [ -f "$BASE.sql" ] || { echo "No encuentro $BASE.sql"; exit 1; }
  read -r -p "Esto sustituye la base de datos y los ficheros de CWP por la copia $BASE. Escribe RESTAURAR: " R
  [ "$R" = "RESTAURAR" ] || { echo "Cancelado."; exit 1; }
  "${DC[@]}" exec -T postgres sh -c 'psql -q -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB"' < "$BASE.sql"
  if [ -f "$BASE-ficheros.tgz" ]; then
    "${DC[@]}" exec -T backend sh -c 'rm -rf /data/cwp/* && tar xzf - -C /data' < "$BASE-ficheros.tgz"
  fi
  "${DC[@]}" restart backend >/dev/null
  echo "✔ Restaurado desde $BASE"
  exit 0
fi

KIT="$ARG"
[ -f "$KIT/cwp_load.py" ] || { echo "No encuentro $KIT/cwp_load.py (carpeta del kit)"; exit 1; }
running backend && running postgres || { echo "CWP no está arrancado: ./cwp.sh up (o ./cwp-mac.sh up)"; exit 1; }
"${DC[@]}" exec -T backend test -f scripts/load_org_package.py \
  || { echo "El backend no tiene el cargador: reconstruye con ./cwp.sh up (o ./cwp-mac.sh up)"; exit 1; }
[ -f "$KIT/config.yaml" ] || echo "⚠ $KIT/config.yaml no existe: se usa config.example.yaml (personas por rol sin asignar)"

"${DC[@]}" exec -T backend rm -rf /tmp/kit
"${DC[@]}" cp "$KIT/." backend:/tmp/kit >/dev/null

case "$MODO" in
  plan)
    "${DC[@]}" exec -T backend python scripts/load_org_package.py plan --kit /tmp/kit
    ;;
  ensayo)
    "${DC[@]}" exec -T backend python scripts/load_org_package.py apply --kit /tmp/kit --ensayo
    ;;
  apply)
    mkdir -p backups
    COPIA="backups/cwp-$(date +%Y%m%d-%H%M%S)"
    echo "== Copia de seguridad =="
    "${DC[@]}" exec -T postgres sh -c 'pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" --clean --if-exists' > "$COPIA.sql"
    "${DC[@]}" exec -T backend tar czf - -C /data cwp > "$COPIA-ficheros.tgz"
    echo "  ✔ $COPIA.sql y $COPIA-ficheros.tgz  (volver atrás: ./cargar_organizacion.sh restore $COPIA)"
    if [ "${CWP_YES:-0}" = "1" ]; then   # confirmación ya pedida por quien llama (cwp-mac.sh)
      "${DC[@]}" exec -T backend python scripts/load_org_package.py apply --kit /tmp/kit --yes
    else
      "${DC[@]}" exec backend python scripts/load_org_package.py apply --kit /tmp/kit
    fi
    NOMBRE=$("${DC[@]}" exec -T backend python -c "
import re,yaml,pathlib
for p in pathlib.Path('/tmp/kit/paquete').rglob('*.md'):
    t=p.read_text(encoding='utf-8')
    if t.startswith('---') and 'paquete-organizacion' in t.split('---')[1]:
        fm=yaml.safe_load(t.split('---')[1]); print(re.split(r'\s+[—–-]\s+', fm['nombre'])[0]); break
" | tr -d '\r')
    if [ -n "$NOMBRE" ] && [ -f "$ENV_FILE" ]; then
      # Portable (GNU y BSD/macOS): sin sed -i
      tmp=$(mktemp)
      grep -v '^CWP_ORG_NAME=' "$ENV_FILE" > "$tmp" || true
      printf 'CWP_ORG_NAME=%s\n' "$NOMBRE" >> "$tmp"
      cat "$tmp" > "$ENV_FILE" && rm -f "$tmp"
      "${DC[@]}" up -d backend >/dev/null
      echo "  ✔ CWP_ORG_NAME=$NOMBRE en $ENV_FILE (backend reiniciado)"
    fi
    ;;
  *)
    sed -n '2,11p' "$0"; exit 1
    ;;
esac

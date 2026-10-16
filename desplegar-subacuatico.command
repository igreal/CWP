#!/bin/bash
# Subacuático en CWP 4.0 · construye los conectores nuevos, ensaya y carga la organización.
# Sustituye la organización actual de CWP (antes guarda una copia en backups/).
cd "$(dirname "$0")"
set -e
LOG="despliegue-subacuatico-$(date +%Y%m%d-%H%M%S).log"
{
  echo "== 1/4 Arranque y construcción (CWP + 8 conectores de Subacuático) =="
  ./cwp-mac.sh up
  echo; echo "== 2/4 Plan de carga =="
  ./cwp-mac.sh cargar paquetes/subacuatico-afiliados plan
  echo; echo "== 3/4 Ensayo (carga completa y vuelta atrás) =="
  ./cwp-mac.sh cargar paquetes/subacuatico-afiliados ensayo
  echo; echo "== 4/4 Carga real (copia de seguridad + sustitución) =="
  echo ORG-SUBACUATICO | ./cwp-mac.sh cargar paquetes/subacuatico-afiliados apply
  echo; ./cwp-mac.sh subacuatico-estado || true
  echo; echo "Listo. Abre http://127.0.0.1:5179"
} 2>&1 | tee "$LOG"
echo "Registro guardado en $LOG · puedes cerrar esta ventana."

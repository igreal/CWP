#!/bin/bash
# CWP 5.0 · construye los .cwpkg de ejemplo a partir de los kits de paquetes/.
#
#   ./paquetes-cwpkg/construir.sh            → paquetes-cwpkg/dist/subacuatico-1.0.0.cwpkg
#   CWP_PACKAGE_SIGNING_KEY=… ./paquetes-cwpkg/construir.sh   (firmado)
#
# Cada ejemplo es una carpeta con manifest.yaml, marca/ y conocimiento/ (general). Los
# departamentos se copian de los kits de paquetes/ (formato «paquete de organización»).
# Se puede ejecutar en el Mac (python3 + PyYAML) o dentro del contenedor backend.
set -euo pipefail
cd "$(dirname "$0")/.."
PY=${PYTHON:-python3}
OUT=paquetes-cwpkg/dist
mkdir -p "$OUT"
FIRMA=()
[ -n "${CWP_PACKAGE_SIGNING_KEY:-}" ] && FIRMA=(--firmar)

build() {  # build <ejemplo> <versión> <depto>=<kit> …
  local nombre=$1 version=$2; shift 2
  local tmp; tmp=$(mktemp -d)
  cp -R "paquetes-cwpkg/$nombre/." "$tmp/"
  for par in "$@"; do
    local depto=${par%%=*} kit=${par#*=}
    mkdir -p "$tmp/departamentos/$depto"
    cp "paquetes/$kit/config.yaml" "$tmp/departamentos/$depto/"
    [ -f "paquetes/$kit/triggers.yaml" ] && cp "paquetes/$kit/triggers.yaml" "$tmp/departamentos/$depto/"
    cp -R "paquetes/$kit/paquete" "$tmp/departamentos/$depto/paquete"
  done
  $PY backend/scripts/cwpkg.py construir "$tmp" "$OUT/$nombre-$version.cwpkg" ${FIRMA[@]+"${FIRMA[@]}"}
  rm -rf "$tmp"
}

build subacuatico 1.0.1 contenidos=subacuatico afiliacion=subacuatico-afiliados

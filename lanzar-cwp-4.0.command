#!/bin/bash
# CWP 4.0 (Kiril) · copia de seguridad, reconstrucción y arranque en el Mac
cd "$(dirname "$0")"
./cwp-mac.sh actualizar
echo
./cwp-mac.sh status
echo
echo "Listo. Abre http://127.0.0.1:5179 · Puedes cerrar esta ventana."

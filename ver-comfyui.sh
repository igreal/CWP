#!/usr/bin/env bash
# Progreso de la descarga del checkpoint FLUX y estado de ComfyUI / MCP-imagenes.
cd "$(dirname "$0")"
TOTAL=17170000000   # flux1-schnell-fp8.safetensors ≈ 17,2 GB
F=/app/ComfyUI/models/checkpoints/flux1-schnell-fp8.safetensors
prev=0
while true; do
  clear
  echo "== ComfyUI · $(date '+%H:%M:%S')   (Ctrl+C para salir)"
  if docker exec cwp-comfyui-1 test -f "$F"; then
    echo "Checkpoint: COMPLETO"
    if docker exec cwp-mcp-imagenes-1 python -c "import urllib.request;urllib.request.urlopen('http://comfyui:8188/system_stats',timeout=3)" 2>/dev/null; then
      echo "ComfyUI: RESPONDE en http://127.0.0.1:8188 · MCP-imagenes conectado"
    else
      echo "ComfyUI: arrancando…"
    fi
  else
    s=$(docker exec cwp-comfyui-1 stat -c %s "$F.part" 2>/dev/null || echo 0)
    pct=$(( s * 100 / TOTAL )); speed=$(( (s - prev) / 5 )); [ $prev -eq 0 ] && speed=0
    left=$(( TOTAL - s )); eta=$([ $speed -gt 0 ] && echo "$(( left / speed / 60 )) min" || echo "…")
    bar=$(printf '%*s' $((pct/2)) '' | tr ' ' '#'); pad=$(printf '%*s' $((50-pct/2)) '')
    printf "Descarga FLUX: [%s%s] %d%%\n" "$bar" "$pad" "$pct"
    printf "  %.2f / 17.17 GB · %.1f MB/s · quedan ~%s\n" "$(echo "$s/1000000000" | bc -l)" "$(echo "$speed/1000000" | bc -l)" "$eta"
    prev=$s
  fi
  echo; echo "== Contenedores"
  docker ps --filter name=comfyui --filter name=mcp-imagenes --format '  {{.Names}}  {{.Status}}'
  echo; echo "== GPU"
  nvidia-smi --query-gpu=utilization.gpu,temperature.gpu,power.draw --format=csv,noheader | sed 's/^/  uso, temp, consumo: /'
  echo; echo "== Últimos logs de comfyui"
  docker logs --tail 4 cwp-comfyui-1 2>&1 | tr '\r' '\n' | grep -v '^\s*$' | tail -4 | cut -c1-120
  sleep 5
done

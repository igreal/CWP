#!/bin/bash
# Arranque de ComfyUI: garantiza el checkpoint FLUX en el volumen de modelos
# (una sola descarga; el volumen lo conserva) y lanza el servidor.
set -e

MODELS="${COMFYUI_MODELS_DIR:-/app/ComfyUI/models}"
CKPT_FILE="${IMAGEN_CKPT_FILE:-flux1-schnell-fp8.safetensors}"
CKPT_URL="${IMAGEN_CKPT_URL:-https://huggingface.co/Comfy-Org/flux1-schnell/resolve/main/flux1-schnell-fp8.safetensors}"

mkdir -p "$MODELS/checkpoints"
if [ ! -f "$MODELS/checkpoints/$CKPT_FILE" ]; then
    echo "[imagenes] descargando $CKPT_FILE (varios GB; solo la primera vez)…"
    CURL_AUTH=()
    if [ -n "${HF_TOKEN:-}" ]; then
        CURL_AUTH=(-H "Authorization: Bearer ${HF_TOKEN}")
    fi
    curl -fL -C - --retry 10 --retry-delay 5 --retry-all-errors "${CURL_AUTH[@]}" \
        -o "$MODELS/checkpoints/$CKPT_FILE.part" "$CKPT_URL"
    mv "$MODELS/checkpoints/$CKPT_FILE.part" "$MODELS/checkpoints/$CKPT_FILE"
    echo "[imagenes] checkpoint listo"
fi

exec python /app/ComfyUI/main.py \
    --listen 0.0.0.0 \
    --port "${COMFYUI_PORT:-8188}" \
    --output-directory "${IMAGEN_OUTPUT_DIR:-/data/imagenes}" \
    "$@"

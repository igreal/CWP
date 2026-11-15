#!/usr/bin/env bash
# CWP 9 en el ZGX: ./cwp-zgx.sh <args de docker compose>
cd "$(dirname "$0")"; exec docker compose --env-file .env.local -f docker-compose.yml -f docker-compose.zgx.yml "$@"

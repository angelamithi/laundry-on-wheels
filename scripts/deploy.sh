#!/usr/bin/env bash
# Run on the VPS from the project folder after pulling new code.
set -euo pipefail
[ -f .env ] || { echo "Missing .env (copy .env.example and fill it in)"; exit 1; }
docker compose up -d --build
docker compose ps
echo "Health:"; docker compose exec -T api python -c "import urllib.request;print(urllib.request.urlopen('http://localhost:8000/api/health').read().decode())"

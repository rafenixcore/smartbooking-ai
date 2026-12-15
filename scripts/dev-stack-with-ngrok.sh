#!/usr/bin/env bash
# Levanta Postgres + API + contenedor ngrok (frontend vive en Vercel desde MVP fase 2)
# y expone endpoints locales. Telegram permanece pausado en esta fase.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

docker compose up -d --build
docker compose --profile ngrok up -d

echo "Stack y túnel iniciados. Configura el callback de WhatsApp en Meta si harás pruebas reales."
echo "Telegram está pausado; este script no registra webhooks de Telegram."

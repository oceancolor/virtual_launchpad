#!/usr/bin/env bash
# Deploy to an Ubuntu host (e.g. 152.136.49.204). Run from the repository root.
# Usage: VLP_HOST=user@152.136.49.204 bash server/deploy/deploy.sh
set -euo pipefail
: "${VLP_HOST:?set VLP_HOST, e.g. user@152.136.49.204}"

ssh "$VLP_HOST" 'mkdir -p /srv/virtual_launchpad'
rsync -az --delete \
  --exclude '.git' --exclude 'server/data' --exclude 'server/.env' \
  --exclude '__pycache__' --exclude '*.pyc' --exclude '.workbuddy' \
  ./ "$VLP_HOST:/srv/virtual_launchpad/"

ssh "$VLP_HOST" 'bash -s' <<'REMOTE'
set -e
cd /srv/virtual_launchpad/server
python3 -m venv /srv/virtual_launchpad/.venv || true
/srv/virtual_launchpad/.venv/bin/pip install -q -r requirements.txt
if [ ! -f /etc/vlp.env ]; then
  cp .env.example /etc/vlp.env
  chmod 600 /etc/vlp.env
  echo "WARN: /etc/vlp.env created from template; fill HY_API_KEY / HUNYUAN_IMAGE_API_KEY"
fi
cp deploy/vlp.service /etc/systemd/system/vlp.service
systemctl daemon-reload
systemctl enable --now vlp
# nginx location blocks: merge deploy/nginx-vlp.conf into maze.conf before `location /`
if ! grep -q 'location \^~ /studio/' /etc/nginx/conf.d/maze.conf; then
  echo "WARN: merge server/deploy/nginx-vlp.conf into /etc/nginx/conf.d/maze.conf before location /"
fi
nginx -t && systemctl reload nginx
curl -sf http://127.0.0.1:8000/health
REMOTE

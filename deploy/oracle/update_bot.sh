#!/usr/bin/env bash
set -euo pipefail

APP_DIR="/opt/summtg"
SERVICE_NAME="summtg"
BRANCH="${1:-main}"

if [[ ! -d "$APP_DIR/.git" ]]; then
  echo "Проект не найден в $APP_DIR"
  exit 1
fi

sudo git -C "$APP_DIR" fetch origin
sudo git -C "$APP_DIR" checkout "$BRANCH"
sudo git -C "$APP_DIR" pull origin "$BRANCH"
sudo "$APP_DIR/.venv/bin/pip" install -r "$APP_DIR/requirements.txt"
sudo systemctl restart "$SERVICE_NAME"
sudo systemctl status "$SERVICE_NAME" --no-pager

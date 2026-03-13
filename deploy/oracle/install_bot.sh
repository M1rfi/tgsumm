#!/usr/bin/env bash
set -euo pipefail

APP_DIR="/opt/summtg"
SERVICE_NAME="summtg"
REPO_URL="${1:-}"
BRANCH="${2:-main}"

if [[ -z "$REPO_URL" ]]; then
  echo "Usage: bash install_bot.sh <repo_url> [branch]"
  exit 1
fi

sudo apt-get update
sudo apt-get install -y python3 python3-venv python3-pip git ffmpeg

if [[ ! -d "$APP_DIR/.git" ]]; then
  sudo rm -rf "$APP_DIR"
  sudo git clone --branch "$BRANCH" "$REPO_URL" "$APP_DIR"
else
  sudo git -C "$APP_DIR" fetch origin
  sudo git -C "$APP_DIR" checkout "$BRANCH"
  sudo git -C "$APP_DIR" pull origin "$BRANCH"
fi

sudo python3 -m venv "$APP_DIR/.venv"
sudo "$APP_DIR/.venv/bin/pip" install --upgrade pip
sudo "$APP_DIR/.venv/bin/pip" install -r "$APP_DIR/requirements.txt"

if [[ ! -f "$APP_DIR/.env" ]]; then
  sudo cp "$APP_DIR/.env.example" "$APP_DIR/.env"
  echo "Заполни $APP_DIR/.env перед запуском сервиса"
fi

sudo cp "$APP_DIR/deploy/oracle/summtg.service" "/etc/systemd/system/${SERVICE_NAME}.service"
sudo systemctl daemon-reload
sudo systemctl enable "$SERVICE_NAME"

echo "Установка завершена."
echo "1. Открой $APP_DIR/.env"
echo "2. Заполни TELEGRAM_BOT_TOKEN и GROQ_API_KEY"
echo "3. Запусти: sudo systemctl restart $SERVICE_NAME"
echo "4. Проверь: sudo systemctl status $SERVICE_NAME --no-pager"

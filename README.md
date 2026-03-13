# SummTG

Telegram-бот для саммаризации голосовых сообщений, аудио и видео через Groq Whisper и Llama.

## Что умеет

- Принимает `voice`, `audio`, `video note` и обычные аудио/видеофайлы
- Извлекает звук через `ffmpeg`
- Делает транскрибацию через Groq Whisper
- Возвращает результат в 4 режимах: `Кратко`, `Конспект`, `Тезисы`, `Таймкоды`
- Если ответ слишком длинный для Telegram, отправляет `.txt` файлом

## Быстрый вывод

Для полного функционала и бесплатного хостинга лучше связка:

- `GitHub` для хранения кода
- `Oracle Cloud Always Free` для постоянного запуска бота

В проект уже добавлены:

- `upload_to_github.py` для быстрой отправки кода в GitHub
- `deploy/oracle/install_bot.sh` для первой установки на Oracle
- `deploy/oracle/update_bot.sh` для обновлений с GitHub
- `deploy/oracle/summtg.service` для автозапуска через systemd

## Локальный запуск

1. Установи Python 3.10+ и `ffmpeg`
2. Установи зависимости:

```bash
pip install -r requirements.txt
```

3. Создай `.env` на основе `.env.example`
4. Запусти:

```bash
python bot.py
```

## Загрузка в GitHub

1. Создай пустой репозиторий на GitHub
2. В `summtg/.env` добавь:

```env
GITHUB_REPO_URL=https://github.com/USERNAME/REPO.git
GITHUB_BRANCH=main
```

3. Отправь проект:

```bash
python upload_to_github.py
```

После следующих правок обновление такое же:

```bash
python upload_to_github.py --message "update bot"
```

## Полная инструкция: Oracle Cloud Always Free

### 1. Создай Oracle VM

Нужна бесплатная `Always Free` виртуалка:

- Region: любой твой домашний регион
- Image: `Ubuntu 22.04` или `Ubuntu 24.04`
- Shape: `VM.Standard.E2.1.Micro` или другой `Always Free`
- Добавь SSH key при создании

### 2. Подключись к серверу

На Windows из PowerShell:

```powershell
ssh ubuntu@SERVER_IP
```

### 3. Установи проект одной командой

На сервере выполни:

```bash
git clone https://github.com/USERNAME/REPO.git /opt/summtg
cd /opt/summtg
bash deploy/oracle/install_bot.sh https://github.com/USERNAME/REPO.git main
```

### 4. Заполни секреты бота

Открой:

```bash
sudo nano /opt/summtg/.env
```

Заполни минимум:

```env
TELEGRAM_BOT_TOKEN=your_telegram_bot_token
GROQ_API_KEY=your_groq_api_key
```

Опционально:

```env
GROQ_WHISPER_MODEL=whisper-large-v3-turbo
GROQ_SUMMARY_MODEL=llama-3.3-70b-versatile
TRANSCRIPT_CHUNK_MINUTES=10
APP_HOST=0.0.0.0
APP_PORT=7860
```

### 5. Запусти бота

```bash
sudo systemctl restart summtg
sudo systemctl status summtg --no-pager
```

### 6. Посмотреть логи

```bash
sudo journalctl -u summtg -f
```

## Как удобно обновлять бота без мороки

### На твоём ПК

После правок:

```bash
python upload_to_github.py --message "update bot"
```

### На Oracle сервере

Одна команда на обновление:

```bash
cd /opt/summtg
bash deploy/oracle/update_bot.sh
```

Скрипт сам:

- сделает `git pull`
- обновит зависимости
- перезапустит бота

## Рекомендуемый рабочий процесс

1. Правишь код локально в `summtg`
2. Запускаешь `python upload_to_github.py --message "..."` 
3. Заходишь по SSH на Oracle
4. Запускаешь `bash /opt/summtg/deploy/oracle/update_bot.sh`
5. Готово

## Важные файлы

- `bot.py` - точка входа
- `config.py` - настройки
- `services/` - обработка медиа, транскрибация, суммаризация
- `upload_to_github.py` - отправка кода в GitHub
- `deploy/oracle/install_bot.sh` - первичная установка на Oracle
- `deploy/oracle/update_bot.sh` - быстрые обновления на сервере
- `deploy/oracle/summtg.service` - автозапуск бота

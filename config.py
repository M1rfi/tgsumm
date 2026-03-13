import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv


load_dotenv()


@dataclass(frozen=True, slots=True)
class Settings:
    telegram_bot_token: str
    groq_api_key: str
    upload_dir: Path
    whisper_model: str
    summary_model: str
    telegram_message_limit: int
    transcript_chunk_minutes: int
    app_host: str
    app_port: int


def _require_env(name: str) -> str:
    value = os.getenv(name, "").strip()
    if not value:
        raise RuntimeError(f"Не задана обязательная переменная окружения: {name}")
    return value


settings = Settings(
    telegram_bot_token=_require_env("TELEGRAM_BOT_TOKEN"),
    groq_api_key=_require_env("GROQ_API_KEY"),
    upload_dir=Path(os.getenv("UPLOAD_DIR", "./temp_processing")).resolve(),
    whisper_model=os.getenv("GROQ_WHISPER_MODEL", "whisper-large-v3-turbo"),
    summary_model=os.getenv("GROQ_SUMMARY_MODEL", "llama-3.3-70b-versatile"),
    telegram_message_limit=int(os.getenv("TELEGRAM_MESSAGE_LIMIT", "3900")),
    transcript_chunk_minutes=int(os.getenv("TRANSCRIPT_CHUNK_MINUTES", "10")),
    app_host=os.getenv("APP_HOST", "0.0.0.0"),
    app_port=int(os.getenv("PORT", os.getenv("APP_PORT", "7860"))),
)

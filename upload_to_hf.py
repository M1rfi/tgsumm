"""
Утилита для загрузки проекта в Hugging Face Space.

Примеры:
    python upload_to_hf.py --repo-id username/my-telegram-space --create
    python upload_to_hf.py --repo-id username/my-telegram-space --token hf_xxx
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
from pathlib import Path

DEFAULT_REPO_ID = "B33nix/tgsumm"


def load_local_env() -> None:
    try:
        from dotenv import load_dotenv  # type: ignore
    except ImportError:
        env_path = Path(__file__).resolve().parent / ".env"
        if not env_path.exists():
            return
        for raw_line in env_path.read_text(encoding="utf-8").splitlines():
            line = raw_line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", maxsplit=1)
            os.environ.setdefault(key.strip(), value.strip())
        return

    load_dotenv()


load_local_env()


def ensure_hf_hub():
    try:
        from huggingface_hub import HfApi
    except ImportError:
        print("Устанавливаю huggingface_hub...")
        subprocess.check_call([sys.executable, "-m", "pip", "install", "huggingface_hub", "-q"])
        from huggingface_hub import HfApi
    return HfApi


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Загрузка проекта в Hugging Face Space")
    parser.add_argument(
        "--repo-id",
        default=os.getenv("HF_SPACE_REPO_ID", "").strip() or DEFAULT_REPO_ID,
        help=f"Например, username/my-space. По умолчанию: {DEFAULT_REPO_ID}",
    )
    parser.add_argument("--token", default=os.getenv("HF_TOKEN", "").strip() or os.getenv("HUGGINGFACEHUB_API_TOKEN", "").strip(), help="HF token")
    parser.add_argument("--source", default=str(Path(__file__).resolve().parent), help="Папка проекта для загрузки")
    parser.add_argument("--message", default="Update Telegram summarizer bot", help="Сообщение коммита")
    parser.add_argument("--create", action="store_true", help="Создать Space, если его еще нет")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    if not args.repo_id:
        print("Ошибка: укажи --repo-id или переменную HF_SPACE_REPO_ID")
        return 1
    if not args.token:
        print("Ошибка: укажи --token или переменную HF_TOKEN")
        return 1

    HfApi = ensure_hf_hub()
    api = HfApi(token=args.token)
    source_dir = Path(args.source).resolve()
    ignore_patterns = [
        ".env",
        ".env.*",
        "__pycache__",
        "*.pyc",
        ".git",
        ".venv",
        "temp_processing",
        "uploads",
        "*.db",
        "*.log",
    ]

    if args.create:
        api.create_repo(
            repo_id=args.repo_id,
            repo_type="space",
            space_sdk="docker",
            exist_ok=True,
        )
        print(f"Space готов: https://huggingface.co/spaces/{args.repo_id}")

    print(f"Загружаю файлы из {source_dir} в https://huggingface.co/spaces/{args.repo_id} ...")
    api.upload_folder(
        folder_path=str(source_dir),
        repo_id=args.repo_id,
        repo_type="space",
        commit_message=args.message,
        ignore_patterns=ignore_patterns,
    )

    print("Готово.")
    print(f"Space: https://huggingface.co/spaces/{args.repo_id}")
    print("Не забудь добавить Secrets в Settings -> Variables and secrets:")
    print("1. TELEGRAM_BOT_TOKEN")
    print("2. GROQ_API_KEY")
    print("Опционально:")
    print("3. GROQ_WHISPER_MODEL")
    print("4. GROQ_SUMMARY_MODEL")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

"""
Удобная загрузка проекта в GitHub.

Примеры:
    python upload_to_github.py --repo-url https://github.com/USER/REPO.git
    python upload_to_github.py --message "update bot"
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
from pathlib import Path


def load_local_env() -> None:
    env_path = Path(__file__).resolve().parent / ".env"
    if not env_path.exists():
        return

    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", maxsplit=1)
        os.environ.setdefault(key.strip(), value.strip())


load_local_env()


BASE_DIR = Path(__file__).resolve().parent


def run_git(*args: str, check: bool = True) -> subprocess.CompletedProcess[str]:
    result = subprocess.run(
        ["git", *args],
        cwd=BASE_DIR,
        text=True,
        capture_output=True,
        check=False,
    )
    if check and result.returncode != 0:
        stderr = (result.stderr or "").strip()
        stdout = (result.stdout or "").strip()
        details = stderr or stdout or f"git {' '.join(args)} failed"

        if "dubious ownership" in details:
            raise RuntimeError(
                "Git заблокировал репозиторий из-за safe.directory.\n"
                f"Выполни один раз:\n"
                f'git config --global --add safe.directory "{BASE_DIR}"'
            )

        if "Author identity unknown" in details:
            raise RuntimeError(
                "В Git не настроены имя и email.\n"
                "Выполни один раз:\n"
                'git config --global user.name "Your Name"\n'
                'git config --global user.email "you@example.com"'
            )

        raise RuntimeError(details)
    return result


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Загрузка проекта в GitHub")
    parser.add_argument(
        "--repo-url",
        default=os.getenv("GITHUB_REPO_URL", "").strip(),
        help="Например, https://github.com/USER/REPO.git или git@github.com:USER/REPO.git",
    )
    parser.add_argument("--branch", default=os.getenv("GITHUB_BRANCH", "main").strip(), help="Ветка для push")
    parser.add_argument("--message", default="Update Telegram summarizer bot", help="Сообщение коммита")
    return parser.parse_args()


def ensure_git_repo(branch: str, repo_url: str) -> None:
    if not (BASE_DIR / ".git").exists():
        run_git("init")
        run_git("checkout", "-b", branch)

    remotes = run_git("remote", check=False)
    remote_names = {line.strip() for line in remotes.stdout.splitlines() if line.strip()}
    if "origin" not in remote_names:
        run_git("remote", "add", "origin", repo_url)
    else:
        run_git("remote", "set-url", "origin", repo_url)


def ensure_branch(branch: str) -> None:
    current = run_git("branch", "--show-current", check=False).stdout.strip()
    if current != branch:
        branches = run_git("branch", "--list", branch, check=False).stdout.strip()
        if branches:
            run_git("checkout", branch)
        else:
            run_git("checkout", "-b", branch)


def main() -> int:
    try:
        args = parse_args()
        if not args.repo_url:
            print("Ошибка: укажи --repo-url или переменную GITHUB_REPO_URL")
            return 1

        ensure_git_repo(branch=args.branch, repo_url=args.repo_url)
        ensure_branch(args.branch)

        run_git("add", ".")
        status = run_git("status", "--porcelain", check=False)
        if not status.stdout.strip():
            print("Изменений для коммита нет.")
        else:
            run_git("commit", "-m", args.message)
            print(f"Коммит создан: {args.message}")

        run_git("push", "-u", "origin", args.branch)
        print(f"Готово. Код отправлен в {args.repo_url} [{args.branch}]")
        return 0
    except RuntimeError as exc:
        print(f"Ошибка: {exc}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())

import asyncio
import html
import logging
import uuid
from dataclasses import dataclass
from pathlib import Path

from aiohttp import web
from aiogram import Bot, Dispatcher, F, types
from aiogram.filters import Command
from aiogram.types import FSInputFile
from aiogram.utils.keyboard import InlineKeyboardBuilder

from config import settings
from services import media, summarizer, transcriber


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger(__name__)


@dataclass(slots=True)
class Job:
    path: Path
    status_message_id: int
    chat_id: int


bot = Bot(token=settings.telegram_bot_token)
dp = Dispatcher()
JOBS: dict[str, Job] = {}
UPLOAD_DIR = settings.upload_dir
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)


MODE_LABELS = {
    "brief": "Кратко",
    "notes": "Конспект",
    "theses": "Тезисы",
    "timecodes": "Таймкоды",
}


def build_job_keyboard(job_id: str) -> types.InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for mode, label in MODE_LABELS.items():
        builder.row(
            types.InlineKeyboardButton(
                text=label,
                callback_data=f"mode:{job_id}:{mode}",
            )
        )
    return builder.as_markup()


def chunk_text(text: str, limit: int) -> list[str]:
    if len(text) <= limit:
        return [text]

    parts: list[str] = []
    remaining = text
    while remaining:
        if len(remaining) <= limit:
            parts.append(remaining)
            break

        split_at = remaining.rfind("\n\n", 0, limit)
        if split_at == -1:
            split_at = remaining.rfind("\n", 0, limit)
        if split_at == -1:
            split_at = remaining.rfind(" ", 0, limit)
        if split_at == -1:
            split_at = limit

        parts.append(remaining[:split_at].strip())
        remaining = remaining[split_at:].strip()

    return [part for part in parts if part]


async def update_status(chat_id: int, message_id: int, text: str) -> None:
    await bot.edit_message_text(
        text=text,
        chat_id=chat_id,
        message_id=message_id,
    )


async def send_result(chat_id: int, job_id: str, title: str, body: str) -> None:
    safe_title = html.escape(title)
    safe_body = html.escape(body)
    message = f"<b>{safe_title}</b>\n\n{safe_body}"
    parts = chunk_text(message, settings.telegram_message_limit)

    if len(parts) == 1:
        await bot.send_message(chat_id=chat_id, text=parts[0], parse_mode="HTML")
        return

    result_path = UPLOAD_DIR / f"result_{job_id}.txt"
    result_path.write_text(f"{title}\n\n{body}", encoding="utf-8")
    try:
        await bot.send_document(
            chat_id=chat_id,
            document=FSInputFile(result_path),
            caption="Результат длинный, поэтому отправил его файлом.",
        )
    finally:
        result_path.unlink(missing_ok=True)


async def cleanup_job(job_id: str, paths: list[Path]) -> None:
    for path in paths:
        try:
            if path.exists():
                path.unlink()
        except OSError:
            logger.warning("Не удалось удалить временный файл %s", path)

    JOBS.pop(job_id, None)


@dp.message(Command("start"))
async def cmd_start(message: types.Message) -> None:
    await message.answer(
        "Привет! Я бот-саммаризатор для Telegram.\n\n"
        "Пришли голосовое сообщение, аудиофайл, видеосообщение или видеофайл, "
        "а затем выбери формат результата: кратко, конспект, тезисы или таймкоды."
    )


@dp.message(Command("help"))
async def cmd_help(message: types.Message) -> None:
    await message.answer(
        "Как пользоваться:\n"
        "1. Отправь аудио или видео в Telegram.\n"
        "2. Дождись загрузки файла.\n"
        "3. Нажми на нужный режим обработки.\n"
        "4. Бот извлечет звук, расшифрует речь через Groq Whisper и подготовит итог."
    )


async def handle_media(message: types.Message, file_id: str, ext: str) -> None:
    status_message = await message.answer("Загружаю файл...")
    job_id = str(uuid.uuid4())
    input_path = UPLOAD_DIR / f"{job_id}{ext}"

    try:
        file_info = await bot.get_file(file_id)
        await bot.download_file(file_info.file_path, destination=input_path)

        JOBS[job_id] = Job(
            path=input_path,
            status_message_id=status_message.message_id,
            chat_id=message.chat.id,
        )

        await update_status(
            chat_id=message.chat.id,
            message_id=status_message.message_id,
            text="Файл получен. Выбери режим суммаризации:",
        )
        await message.answer(
            "Доступные режимы:",
            reply_markup=build_job_keyboard(job_id),
        )
    except Exception as exc:
        logger.exception("Ошибка при получении файла")
        await update_status(
            chat_id=message.chat.id,
            message_id=status_message.message_id,
            text=f"Не удалось загрузить файл: {exc}",
        )
        input_path.unlink(missing_ok=True)


@dp.message(F.voice)
async def handle_voice(message: types.Message) -> None:
    await handle_media(message, message.voice.file_id, ".oga")


@dp.message(F.video_note)
async def handle_video_note(message: types.Message) -> None:
    await handle_media(message, message.video_note.file_id, ".mp4")


@dp.message(F.audio)
async def handle_audio(message: types.Message) -> None:
    extension = Path(message.audio.file_name or "audio.mp3").suffix or ".mp3"
    await handle_media(message, message.audio.file_id, extension)


@dp.message(F.document)
async def handle_document(message: types.Message) -> None:
    mime_type = message.document.mime_type or ""
    if mime_type.startswith(("audio/", "video/")):
        extension = Path(message.document.file_name or "media.bin").suffix or ".bin"
        await handle_media(message, message.document.file_id, extension)
        return

    await message.answer("Поддерживаются только аудио- и видеофайлы.")


@dp.callback_query(F.data.startswith("mode:"))
async def process_callback(callback: types.CallbackQuery) -> None:
    try:
        _, job_id, mode = callback.data.split(":", maxsplit=2)
    except ValueError:
        await callback.answer("Некорректная команда.", show_alert=True)
        return

    job = JOBS.get(job_id)
    if job is None:
        await callback.answer("Задача не найдена или уже очищена.", show_alert=True)
        return

    input_path = job.path
    audio_path = UPLOAD_DIR / f"{job_id}.wav"

    await callback.answer("Начинаю обработку...")
    if callback.message is not None:
        try:
            await callback.message.edit_reply_markup(reply_markup=None)
        except Exception:
            logger.debug("Не удалось убрать клавиатуру у сообщения с режимами")

    try:
        await update_status(job.chat_id, job.status_message_id, "Извлекаю аудио...")
        await media.extract_audio(input_path, audio_path)

        await update_status(job.chat_id, job.status_message_id, "Распознаю речь...")
        transcript, segments = await transcriber.transcribe_audio(audio_path)
        if not transcript.strip():
            raise ValueError("Не удалось распознать текст в аудио.")

        await update_status(job.chat_id, job.status_message_id, "Готовлю итог...")
        result = await summarizer.generate(mode=mode, text=transcript, segments=segments)
        title = MODE_LABELS.get(mode, "Результат")

        await send_result(job.chat_id, job_id, title, result)
        await bot.delete_message(chat_id=job.chat_id, message_id=job.status_message_id)
    except Exception as exc:
        logger.exception("Ошибка при обработке задачи %s", job_id)
        await update_status(
            chat_id=job.chat_id,
            message_id=job.status_message_id,
            text=f"Ошибка при обработке: {exc}",
        )
    finally:
        await cleanup_job(job_id, [input_path, audio_path])


@dp.message()
async def fallback_message(message: types.Message) -> None:
    await message.answer("Пришли голосовое сообщение, аудио или видеофайл, и я сделаю саммари.")


async def main() -> None:
    logger.info("Запуск Telegram-бота")
    app = web.Application()
    app.router.add_get("/", health_handler)
    app.router.add_get("/health", health_handler)

    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, host=settings.app_host, port=settings.app_port)
    await site.start()
    logger.info("Health server listening on %s:%s", settings.app_host, settings.app_port)

    try:
        await dp.start_polling(bot)
    finally:
        await runner.cleanup()


async def health_handler(_: web.Request) -> web.Response:
    return web.json_response(
        {
            "status": "ok",
            "service": "telegram-summarizer-bot",
        }
    )


if __name__ == "__main__":
    asyncio.run(main())

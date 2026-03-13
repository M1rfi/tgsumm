import asyncio
import os
from pathlib import Path

from groq import Groq

from config import settings
from services.media import run_cmd


MAX_GROQ_FILE_MB = 24
RETRY_STATUSES = ("429", "500", "502", "503", "504")


async def transcribe_audio(audio_path: Path) -> tuple[str, list[dict]]:
    file_size_mb = os.path.getsize(audio_path) / (1024 * 1024)
    if file_size_mb < MAX_GROQ_FILE_MB:
        return await _transcribe_chunk(audio_path, offset_sec=0)
    return await _transcribe_in_chunks(audio_path)


async def _transcribe_chunk(path: Path, offset_sec: float) -> tuple[str, list[dict]]:
    max_retries = 4
    for attempt in range(max_retries):
        try:
            loop = asyncio.get_running_loop()
            return await loop.run_in_executor(None, _groq_sync, path, settings.groq_api_key, settings.whisper_model, offset_sec)
        except Exception as exc:
            is_retryable = any(status in str(exc) for status in RETRY_STATUSES)
            if not is_retryable or attempt == max_retries - 1:
                raise
            await asyncio.sleep(20 + attempt * 15)


def _groq_sync(path: Path, api_key: str, model: str, offset_sec: float) -> tuple[str, list[dict]]:
    client = Groq(api_key=api_key)
    with path.open("rb") as audio_file:
        response = client.audio.transcriptions.create(
            file=(path.name, audio_file.read()),
            model=model,
            response_format="verbose_json",
            timestamp_granularities=["segment"],
        )

    transcript = (response.text or "").strip()
    segments: list[dict] = []
    for segment in getattr(response, "segments", []) or []:
        segment_data = segment if isinstance(segment, dict) else segment.model_dump()
        segments.append(
            {
                "start": float(segment_data.get("start", 0)) + offset_sec,
                "end": float(segment_data.get("end", 0)) + offset_sec,
                "text": segment_data.get("text", "").strip(),
            }
        )
    return transcript, segments


async def _transcribe_in_chunks(audio_path: Path) -> tuple[str, list[dict]]:
    chunk_duration_sec = settings.transcript_chunk_minutes * 60
    chunk_dir = audio_path.parent / f"chunks_{audio_path.stem}"
    chunk_dir.mkdir(parents=True, exist_ok=True)

    _, stderr, code = await run_cmd(
        [
            "ffmpeg",
            "-y",
            "-i",
            str(audio_path),
            "-f",
            "segment",
            "-segment_time",
            str(chunk_duration_sec),
            "-c",
            "copy",
            str(chunk_dir / "chunk_%03d.wav"),
        ]
    )
    if code != 0:
        raise RuntimeError(f"Не удалось нарезать аудио на части: {stderr.strip()}")

    transcript_parts: list[str] = []
    all_segments: list[dict] = []
    chunk_paths = sorted(chunk_dir.glob("chunk_*.wav"))
    if not chunk_paths:
        raise RuntimeError("ffmpeg не создал части для транскрибации.")

    try:
        for index, chunk_path in enumerate(chunk_paths):
            text, segments = await _transcribe_chunk(chunk_path, offset_sec=index * chunk_duration_sec)
            transcript_parts.append(text)
            all_segments.extend(segments)
            chunk_path.unlink(missing_ok=True)
            await asyncio.sleep(2)
    finally:
        try:
            chunk_dir.rmdir()
        except OSError:
            pass

    return "\n".join(part for part in transcript_parts if part.strip()), all_segments

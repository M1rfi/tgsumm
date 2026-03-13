import asyncio

from groq import Groq

from config import settings


PROMPTS = {
    "brief": "Сделай краткое саммари текста в 5-7 предложениях. Пиши по-русски, без воды, только суть.",
    "notes": "Сделай структурированный конспект текста на русском языке. Используй короткие заголовки и списки там, где это уместно.",
    "theses": "Выдели 10 главных тезисов текста. Каждый тезис должен быть коротким и полезным.",
    "timecodes": (
        "На основе расшифровки составь логические таймкоды в формате "
        "'ММ:СС - название блока'. Выделяй только реальные смысловые переходы."
    ),
}


async def generate(mode: str, text: str, segments: list[dict]) -> str:
    prompt = PROMPTS.get(mode)
    if prompt is None:
        raise ValueError(f"Неизвестный режим суммаризации: {mode}")

    payload = build_payload(mode=mode, text=text, segments=segments)
    loop = asyncio.get_running_loop()
    return await loop.run_in_executor(None, _ask_groq, prompt, payload)


def build_payload(mode: str, text: str, segments: list[dict]) -> str:
    if mode != "timecodes":
        return text

    lines: list[str] = []
    for segment in segments[:200]:
        start = format_time(segment.get("start", 0))
        segment_text = str(segment.get("text", "")).strip()
        if segment_text:
            lines.append(f"{start} {segment_text}")
    return "\n".join(lines) if lines else text


def _ask_groq(prompt: str, text: str) -> str:
    client = Groq(api_key=settings.groq_api_key)
    completion = client.chat.completions.create(
        model=settings.summary_model,
        messages=[
            {
                "role": "system",
                "content": (
                    "Ты помогаешь делать качественные саммари и конспекты. "
                    "Всегда отвечай по-русски, ясно и структурированно."
                ),
            },
            {
                "role": "user",
                "content": f"{prompt}\n\nТекст для анализа:\n{text}",
            },
        ],
        temperature=0.3,
        max_tokens=2048,
    )
    content = completion.choices[0].message.content or ""
    return content.strip()


def format_time(seconds: float | int) -> str:
    total_seconds = max(int(seconds), 0)
    minutes, seconds = divmod(total_seconds, 60)
    hours, minutes = divmod(minutes, 60)
    if hours:
        return f"{hours:02d}:{minutes:02d}:{seconds:02d}"
    return f"{minutes:02d}:{seconds:02d}"

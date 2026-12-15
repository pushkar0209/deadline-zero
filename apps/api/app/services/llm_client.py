import json
import logging

import httpx

from app.core.config import settings

logger = logging.getLogger("deadline_zero.llm")


def is_llm_configured() -> bool:
    return bool(settings.gemini_api_key or settings.openai_api_key)


async def generate_llm_text(
    *,
    system_prompt: str,
    user_prompt: str,
    temperature: float = 0.25,
    max_tokens: int = 900,
) -> str | None:
    """Call Gemini (preferred) or OpenAI if configured; return None on missing key or error."""
    if settings.gemini_api_key:
        model = settings.ai_model or "gemini-2.5-flash"
        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
        )
        payload = {
            "system_instruction": {"parts": [{"text": system_prompt}]},
            "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
            "generationConfig": {
                "temperature": temperature,
                "maxOutputTokens": max_tokens,
            },
        }
        try:
            async with httpx.AsyncClient(timeout=20.0) as client:
                resp = await client.post(
                    url,
                    params={"key": settings.gemini_api_key},
                    json=payload,
                )
                resp.raise_for_status()
                data = resp.json()
                candidates = data.get("candidates") or []
                if candidates:
                    parts = (candidates[0].get("content") or {}).get("parts") or []
                    text = "".join(str(p.get("text", "")) for p in parts).strip()
                    if text:
                        return text
        except (httpx.HTTPError, ValueError, KeyError) as exc:
            logger.warning("Gemini request failed, falling back to deterministic engine: %s", exc)

    if settings.openai_api_key:
        model = settings.ai_model if settings.ai_model.startswith("gpt-") else "gpt-4o-mini"
        try:
            async with httpx.AsyncClient(timeout=20.0) as client:
                resp = await client.post(
                    "https://api.openai.com/v1/chat/completions",
                    headers={"Authorization": f"Bearer {settings.openai_api_key}"},
                    json={
                        "model": model,
                        "temperature": temperature,
                        "max_tokens": max_tokens,
                        "messages": [
                            {"role": "system", "content": system_prompt},
                            {"role": "user", "content": user_prompt},
                        ],
                    },
                )
                resp.raise_for_status()
                data = resp.json()
                choices = data.get("choices") or []
                if choices:
                    text = str((choices[0].get("message") or {}).get("content", "")).strip()
                    if text:
                        return text
        except (httpx.HTTPError, ValueError, KeyError) as exc:
            logger.warning("OpenAI request failed, falling back to deterministic engine: %s", exc)

    return None


async def generate_llm_json(
    *,
    system_prompt: str,
    user_prompt: str,
    temperature: float = 0.2,
    max_tokens: int = 1100,
) -> dict | None:
    text = await generate_llm_text(
        system_prompt=f"{system_prompt}\nRespond strictly with valid JSON only, no markdown fences.",
        user_prompt=user_prompt,
        temperature=temperature,
        max_tokens=max_tokens,
    )
    if not text:
        return None
    cleaned = text.strip()
    if cleaned.startswith("```"):
        cleaned = cleaned.strip("`")
        if cleaned.startswith("json"):
            cleaned = cleaned[4:].strip()
    try:
        parsed = json.loads(cleaned)
        return parsed if isinstance(parsed, dict) else None
    except json.JSONDecodeError:
        return None

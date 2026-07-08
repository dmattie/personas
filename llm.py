"""Gemini call wrapper: builds contents from session history and retries
transient failures with exponential backoff + jitter.
"""

import random
import time

from google import genai
from google.genai import types

MODEL_NAME = "gemini-2.5-flash"  # change here to swap models everywhere
TEMPERATURE = 0.8
MAX_OUTPUT_TOKENS = 800
MAX_RETRIES = 3  # retries after the first attempt; delays 1s, 2s, 4s (+ jitter)
BASE_DELAY_SECONDS = 1.0


class ConfigError(RuntimeError):
    """Non-retryable error: bad API key or malformed request."""


class BusyError(RuntimeError):
    """Retries exhausted on a transient error (rate limit / server unavailable)."""


def _status_code(exc: Exception) -> int | None:
    code = getattr(exc, "code", None)
    if isinstance(code, int):
        return code
    message = str(exc)
    if "RESOURCE_EXHAUSTED" in message or "429" in message:
        return 429
    if "UNAVAILABLE" in message or "503" in message:
        return 503
    for candidate in (400, 401, 403):
        if str(candidate) in message:
            return candidate
    return None


def _build_contents(history: list[dict]) -> list[types.Content]:
    return [
        types.Content(role=m["role"], parts=[types.Part.from_text(text=m["text"])])
        for m in history
    ]


def get_client(api_key: str) -> genai.Client:
    return genai.Client(api_key=api_key)


def generate_reply(client: genai.Client, system_prompt: str, history: list[dict]) -> str:
    """Call Gemini with the full conversation history, retrying transient errors.

    Raises ConfigError on auth/bad-request failures (do not retry) and
    BusyError once retries are exhausted on rate-limit/server errors.
    """
    contents = _build_contents(history)
    config = types.GenerateContentConfig(
        system_instruction=system_prompt,
        temperature=TEMPERATURE,
        max_output_tokens=MAX_OUTPUT_TOKENS,
    )

    delay = BASE_DELAY_SECONDS
    last_exc: Exception | None = None
    for attempt in range(MAX_RETRIES + 1):
        try:
            response = client.models.generate_content(
                model=MODEL_NAME,
                contents=contents,
                config=config,
            )
            return response.text
        except Exception as exc:  # noqa: BLE001 - classify below
            status = _status_code(exc)
            if status in (400, 401, 403):
                raise ConfigError(f"Gemini API configuration error ({status}).") from exc
            last_exc = exc
            if attempt == MAX_RETRIES:
                break
            time.sleep(delay + random.uniform(0, delay * 0.5))
            delay *= 2

    raise BusyError("The customer is thinking — please resend in a moment.") from last_exc

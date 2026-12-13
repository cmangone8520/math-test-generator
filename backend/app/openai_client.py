"""OpenAI integration for generating word problems and spelling words.

The API key is loaded from the backend .env file (OPENAI_API_KEY).
If the key is not set or the API call fails, the system falls back
to template-based generation.
"""

import hashlib
import json
import logging
import os
import threading
import time
from collections import deque

from dotenv import load_dotenv
from openai import OpenAI, OpenAIError

logger = logging.getLogger(__name__)

# Load .env from the backend directory
load_dotenv(os.path.join(os.path.dirname(os.path.dirname(__file__)), ".env"))

_client: OpenAI | None = None

MAX_TTS_WORD_LENGTH = 50
TTS_CACHE_DIR = os.environ.get(
    "TTS_CACHE_DIR",
    os.path.join(os.path.dirname(os.path.dirname(__file__)), "tts_cache"),
)


class OpenAIRateLimitExceeded(Exception):
    """Raised when the shared OpenAI call budget is used up."""


class _CallLimiter:
    """Shared per-minute and daily cap on paid OpenAI calls."""

    def __init__(self, per_minute: int, per_day: int):
        self.per_minute = per_minute
        self.per_day = per_day
        self._lock = threading.Lock()
        self._recent: deque[float] = deque()
        self._day = time.strftime("%Y-%m-%d")
        self._day_count = 0

    def acquire(self) -> None:
        now = time.monotonic()
        today = time.strftime("%Y-%m-%d")
        with self._lock:
            if today != self._day:
                self._day = today
                self._day_count = 0
            while self._recent and now - self._recent[0] >= 60:
                self._recent.popleft()
            if self._day_count >= self.per_day:
                raise OpenAIRateLimitExceeded("Daily OpenAI call limit reached")
            if len(self._recent) >= self.per_minute:
                raise OpenAIRateLimitExceeded("OpenAI calls per minute limit reached")
            self._recent.append(now)
            self._day_count += 1


limiter = _CallLimiter(
    per_minute=int(os.getenv("OPENAI_MAX_CALLS_PER_MINUTE", "60")),
    per_day=int(os.getenv("OPENAI_MAX_CALLS_PER_DAY", "1000")),
)


def _get_client() -> OpenAI | None:
    """Return a cached OpenAI client, or None if the key is not configured."""
    global _client
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        return None
    if _client is None:
        # Retries would make extra billed calls that the limiter does not count.
        _client = OpenAI(api_key=api_key, max_retries=0)
    return _client


def generate_word_problem(
    grade_level: int,
    difficulty: str,
    underlying_operation: str,
) -> dict[str, str | float] | None:
    """Use OpenAI to generate a word problem.

    Returns a dict with keys "question" (str) and "answer" (float),
    or None if the API is unavailable or the response is invalid.
    """
    client = _get_client()
    if client is None:
        return None

    grade_descriptor = _grade_descriptor(grade_level)
    op_hint = _operation_hint(underlying_operation)

    prompt = (
        f"Create a single math word problem for a {grade_descriptor} student. "
        f"Difficulty: {difficulty}. "
        f"The problem should involve {op_hint}. "
        f"The answer must be a whole number (integer). "
        f"Keep the language age-appropriate and the scenario realistic. "
        f"Also provide the mathematical equation that solves the problem "
        f"(e.g. '3 + 5' or '6 × 4' or '10 - 3' or '20 ÷ 5'). "
        f"Respond ONLY with valid JSON in this exact format: "
        f'{{"question": "...", "equation": "3 + 5", "answer": 8}}'
    )

    limiter.acquire()
    try:
        response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {
                    "role": "system",
                    "content": (
                        "You are a math teacher who creates engaging word problems. "
                        "Always respond with valid JSON only, no extra text."
                    ),
                },
                {"role": "user", "content": prompt},
            ],
            temperature=0.8,
            max_tokens=200,
        )

        content = response.choices[0].message.content
        if not content:
            return None

        # Strip markdown code fences if present
        content = content.strip()
        if content.startswith("```"):
            lines = content.split("\n")
            # Remove first and last lines (``` markers)
            lines = [line for line in lines if not line.strip().startswith("```")]
            content = "\n".join(lines).strip()

        data = json.loads(content)
        if not isinstance(data, dict):
            return None

        question = data.get("question")
        answer = data.get("answer")
        equation = data.get("equation", "")

        if not isinstance(question, str) or question.strip() == "":
            return None
        if not isinstance(answer, (int, float)) or isinstance(answer, bool):
            return None
        if not isinstance(equation, str):
            return None

        result: dict[str, str | float] = {
            "question": question.strip(),
            "answer": float(answer),
        }
        if equation.strip():
            result["equation"] = equation.strip()
        return result

    except (OpenAIError, json.JSONDecodeError, KeyError, IndexError) as exc:
        logger.warning("OpenAI word problem generation failed: %s", exc)
        return None


def _grade_descriptor(grade_level: int) -> str:
    """Return a human-readable grade description."""
    if grade_level <= 2:
        return f"grade {grade_level} (ages 6-8)"
    elif grade_level <= 4:
        return f"grade {grade_level} (ages 8-10)"
    elif grade_level <= 6:
        return f"grade {grade_level} (ages 10-12)"
    elif grade_level <= 8:
        return f"grade {grade_level} (ages 12-14)"
    else:
        return f"grade {grade_level} (ages 14-18)"


def _operation_hint(operation: str) -> str:
    """Return a natural-language hint for the operation."""
    hints = {
        "addition": "adding numbers together",
        "subtraction": "subtracting one number from another",
        "multiplication": "multiplying numbers",
        "division": "dividing numbers evenly (whole number result)",
    }
    return hints.get(operation, "basic arithmetic")


# ---------------------------------------------------------------------------
# Spelling word generation
# ---------------------------------------------------------------------------

def generate_spelling_words(
    grade_level: int,
    num_words: int,
) -> list[dict[str, str]] | None:
    """Use OpenAI to generate grade-appropriate spelling words.

    Returns a list of dicts with keys "word" (str), "hint" (str),
    and "difficulty" (str), or None if the API is unavailable.
    """
    client = _get_client()
    if client is None:
        return None

    grade_desc = _grade_descriptor(grade_level)

    prompt = (
        f"Generate {num_words} spelling words appropriate for a {grade_desc} student. "
        f"Include a mix of easy, medium, and hard words for that grade level. "
        f"For each word, provide a short hint or definition (one sentence, age-appropriate). "
        f"Respond ONLY with valid JSON in this exact format: "
        f'{{"words": [{{"word": "example", "hint": "a thing used to show how something works", "difficulty": "easy"}}]}}'
        f"\nDifficulty must be one of: easy, medium, hard."
    )

    limiter.acquire()
    try:
        response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {
                    "role": "system",
                    "content": (
                        "You are a spelling teacher who creates grade-appropriate spelling lists. "
                        "Always respond with valid JSON only, no extra text."
                    ),
                },
                {"role": "user", "content": prompt},
            ],
            temperature=0.8,
            max_tokens=1500,
        )

        content = response.choices[0].message.content
        if not content:
            return None

        # Strip markdown code fences if present
        content = content.strip()
        if content.startswith("```"):
            lines = content.split("\n")
            lines = [line for line in lines if not line.strip().startswith("```")]
            content = "\n".join(lines).strip()

        data = json.loads(content)
        if not isinstance(data, dict):
            return None

        words_list = data.get("words")
        if not isinstance(words_list, list):
            return None

        result: list[dict[str, str]] = []
        for item in words_list:
            if not isinstance(item, dict):
                return None

            word = item.get("word", "")
            hint = item.get("hint", "")
            difficulty = item.get("difficulty", "medium")
            if not all(isinstance(value, str) for value in (word, hint, difficulty)):
                return None

            word = word.strip().lower()
            hint = hint.strip()
            difficulty = difficulty.strip().lower()
            if difficulty not in ("easy", "medium", "hard"):
                difficulty = "medium"
            if word:
                result.append({"word": word, "hint": hint, "difficulty": difficulty})

        return result if result else None

    except (OpenAIError, json.JSONDecodeError, KeyError, IndexError) as exc:
        logger.warning("OpenAI spelling word generation failed: %s", exc)
        return None


def generate_tts_audio(word: str) -> bytes | None:
    """Return MP3 audio for a spelling word, using an on-disk cache.

    Only cache misses call OpenAI TTS. Returns None if the word is too long
    or the API is unavailable.
    """
    word = word.strip().lower()
    if not word or len(word) > MAX_TTS_WORD_LENGTH:
        return None

    cache_path = os.path.join(
        TTS_CACHE_DIR, hashlib.sha256(word.encode()).hexdigest() + ".mp3"
    )
    try:
        with open(cache_path, "rb") as f:
            return f.read()
    except FileNotFoundError:
        pass

    client = _get_client()
    if client is None:
        return None

    limiter.acquire()
    try:
        response = client.audio.speech.create(
            model="tts-1",
            voice="alloy",
            input=word,
            response_format="mp3",
        )
        audio = response.content
    except OpenAIError as exc:
        logger.warning("OpenAI TTS generation failed for '%s': %s", word, exc)
        return None

    tmp_path = f"{cache_path}.{os.getpid()}.{threading.get_ident()}.tmp"
    try:
        os.makedirs(TTS_CACHE_DIR, exist_ok=True)
        with open(tmp_path, "wb") as f:
            f.write(audio)
        os.replace(tmp_path, cache_path)
    except OSError as exc:
        logger.warning("Could not cache TTS audio for '%s': %s", word, exc)
    return audio

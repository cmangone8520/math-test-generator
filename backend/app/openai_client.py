"""OpenAI integration for generating word problems.

The API key is loaded from the backend .env file (OPENAI_API_KEY).
If the key is not set or the API call fails, the system falls back
to template-based word problem generation.
"""

import json
import logging
import os

from dotenv import load_dotenv
from openai import OpenAI, OpenAIError

logger = logging.getLogger(__name__)

# Load .env from the backend directory
load_dotenv(os.path.join(os.path.dirname(os.path.dirname(__file__)), ".env"))

_client: OpenAI | None = None


def _get_client() -> OpenAI | None:
    """Return a cached OpenAI client, or None if the key is not configured."""
    global _client
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        return None
    if _client is None:
        _client = OpenAI(api_key=api_key)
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

        question = data.get("question")
        answer = data.get("answer")
        equation = data.get("equation")

        if not isinstance(question, str) or question.strip() == "":
            return None
        if not isinstance(answer, (int, float)):
            return None

        result: dict[str, str | float] = {
            "question": question.strip(),
            "answer": float(answer),
        }
        if isinstance(equation, str) and equation.strip():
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

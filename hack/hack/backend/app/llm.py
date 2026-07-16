"""Single OpenAI client shared by all four agent roles.

All agents use the SAME model. An "agent" is a role (system prompt + strict
Pydantic response schema), not a separate model. No mocks, no fallbacks: if the
API key is missing or a call fails, we raise loudly.
"""

from __future__ import annotations

import os
from typing import Type, TypeVar

from dotenv import load_dotenv
from openai import OpenAI
from pydantic import BaseModel

load_dotenv()

T = TypeVar("T", bound=BaseModel)

_MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
_client: OpenAI | None = None


def _get_client() -> OpenAI:
    global _client
    if _client is None:
        api_key = os.getenv("OPENAI_API_KEY")
        if not api_key:
            raise RuntimeError(
                "OPENAI_API_KEY is not set. Copy backend/.env.example to "
                "backend/.env and add your key. This app has no offline fallback."
            )
        _client = OpenAI(api_key=api_key)
    return _client


def generate_structured(
    *,
    system_prompt: str,
    user_prompt: str,
    schema: Type[T],
    temperature: float = 0.4,
) -> T:
    """Call OpenAI and return a validated instance of `schema`.

    Uses the SDK's structured-output parse API. Raises if the model returns
    nothing parseable.
    """
    client = _get_client()
    completion = client.chat.completions.parse(
        model=_MODEL,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        response_format=schema,
        temperature=temperature,
    )

    message = completion.choices[0].message
    if message.refusal:
        raise RuntimeError(f"OpenAI refused the request: {message.refusal}")

    parsed = message.parsed
    if isinstance(parsed, schema):
        return parsed

    if message.content:
        return schema.model_validate_json(message.content)

    raise RuntimeError(
        f"OpenAI returned no parseable content for schema {schema.__name__}."
    )


def model_name() -> str:
    return _MODEL

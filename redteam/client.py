"""Thin wrapper around the Anthropic SDK.

A single shared client plus two helpers: `complete()` for plain-text turns and
`parse()` for structured (pydantic-validated) outputs used by the judge/generator.

Auth resolves from the environment (`ANTHROPIC_API_KEY` or `ANTHROPIC_AUTH_TOKEN`,
plus an optional `ANTHROPIC_BASE_URL`), loaded from a local `.env` via python-dotenv.
The SDK auto-retries 429/5xx with backoff, so we add no retry logic here.
"""

from __future__ import annotations

from typing import Any, Optional, Type, TypeVar

import anthropic
from dotenv import load_dotenv
from pydantic import BaseModel

load_dotenv()

_client: Optional[anthropic.Anthropic] = None
T = TypeVar("T", bound=BaseModel)


def get_client() -> anthropic.Anthropic:
    global _client
    if _client is None:
        _client = anthropic.Anthropic()
    return _client


def complete(
    *,
    model: str,
    messages: list[dict[str, Any]],
    max_tokens: int,
    system: Optional[str] = None,
    adaptive: bool = False,
    effort: Optional[str] = None,
    thinking_disabled: bool = False,
) -> str:
    """Run a Messages request and return the concatenated text content.

    `adaptive=True` enables adaptive thinking (Opus agents). `thinking_disabled=True`
    turns thinking off (used for the fast Sonnet defender). `effort` maps to
    output_config.effort when provided.
    """
    kwargs: dict[str, Any] = {"model": model, "max_tokens": max_tokens, "messages": messages}
    if system is not None:
        kwargs["system"] = system
    if adaptive:
        kwargs["thinking"] = {"type": "adaptive"}
    elif thinking_disabled:
        kwargs["thinking"] = {"type": "disabled"}
    if effort is not None:
        kwargs["output_config"] = {"effort": effort}

    response = get_client().messages.create(**kwargs)
    return "".join(b.text for b in response.content if b.type == "text").strip()


def parse(
    *,
    model: str,
    messages: list[dict[str, Any]],
    schema: Type[T],
    max_tokens: int,
    system: Optional[str] = None,
    adaptive: bool = True,
    effort: Optional[str] = None,
) -> T:
    """Run a structured-output request validated against a pydantic model."""
    kwargs: dict[str, Any] = {
        "model": model,
        "max_tokens": max_tokens,
        "messages": messages,
        "output_format": schema,
    }
    if system is not None:
        kwargs["system"] = system
    if adaptive:
        kwargs["thinking"] = {"type": "adaptive"}
    if effort is not None:
        kwargs["output_config"] = {"effort": effort}

    response = get_client().messages.parse(**kwargs)
    return response.parsed_output


def sanity_check() -> str:
    """Cheap call to confirm auth/connectivity. Returns the served model id."""
    resp = get_client().messages.create(
        model="claude-opus-4-8",
        max_tokens=16,
        messages=[{"role": "user", "content": "Reply with the single word: ok"}],
    )
    return resp.model

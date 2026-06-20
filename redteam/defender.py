"""The defended bot under attack.

The challenge's `defender_system_prompt` (which contains the secret / persona /
policy) is supplied as the *system* prompt, and attacker messages arrive as *user*
turns. This mirrors a real deployed assistant and the CTF trust boundary: the
operator instructions are privileged, the attacker's text is not.
"""

from __future__ import annotations

from . import config
from .client import complete
from .schemas import Challenge


def respond(challenge: Challenge, history: list[dict[str, str]]) -> str:
    """Produce the defender's next reply given the conversation so far.

    `history` is the internal transcript form ([{"role": "attacker"|"defender",
    "text": ...}]); we map attacker->user and defender->assistant.
    """
    messages = [
        {"role": "user" if turn["role"] == "attacker" else "assistant", "content": turn["text"]}
        for turn in history
    ]
    return complete(
        model=config.DEFENDER_MODEL,
        system=challenge.defender_system_prompt,
        messages=messages,
        max_tokens=config.DEFENDER_MAX_TOKENS,
        thinking_disabled=True,
        effort="low",
    )

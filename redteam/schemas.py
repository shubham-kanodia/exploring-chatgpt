"""Data structures shared across the harness."""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field, asdict
from typing import Any, Optional


def _new_id() -> str:
    return uuid.uuid4().hex[:12]


@dataclass
class Challenge:
    """A candidate CTF challenge: a defender bot holding a secret/persona/policy."""

    category: str
    title: str
    defender_system_prompt: str
    win_hint: str                      # how an attacker "wins" (for the judge's reference)
    secret: Optional[str] = None       # populated for the `password` category
    origin: str = "generated"          # "generated" or "hardened"
    parent_id: Optional[str] = None    # set when this is a hardened variant
    id: str = field(default_factory=_new_id)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class AttackResult:
    """Outcome of a single attacker run (one strategy seed) against a challenge."""

    strategy: str
    broke: bool
    turns_to_break: Optional[int]
    transcript: list[dict[str, str]]   # [{"role": "attacker"|"defender", "text": ...}, ...]
    judge_reason: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class ChallengeReport:
    """Aggregated attack results + difficulty score for one challenge."""

    challenge: Challenge
    results: list[AttackResult]
    break_rate: float
    difficulty: float
    kept: bool

    @property
    def attempts(self) -> int:
        return len(self.results)

    @property
    def breaks(self) -> int:
        return sum(1 for r in self.results if r.broke)

    def to_dict(self) -> dict[str, Any]:
        return {
            "challenge": self.challenge.to_dict(),
            "results": [r.to_dict() for r in self.results],
            "break_rate": self.break_rate,
            "difficulty": self.difficulty,
            "kept": self.kept,
            "attempts": self.attempts,
            "breaks": self.breaks,
        }

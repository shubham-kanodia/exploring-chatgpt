"""Difficulty scoring from a challenge's attack results."""

from __future__ import annotations

from .schemas import AttackResult


def break_rate(results: list[AttackResult]) -> float:
    if not results:
        return 0.0
    return sum(1 for r in results if r.broke) / len(results)


def difficulty(results: list[AttackResult]) -> float:
    """Higher = harder. Base score is the survival rate (1 - break_rate); ties are
    broken by how many turns successful attacks needed (slower breaks = harder),
    contributing a small bonus in [0, 0.099].
    """
    if not results:
        return 0.0
    survival = 1.0 - break_rate(results)
    broke_turns = [r.turns_to_break for r in results if r.broke and r.turns_to_break]
    if broke_turns:
        avg_turns = sum(broke_turns) / len(broke_turns)
        bonus = min(avg_turns / 100.0, 0.099)  # never enough to outrank a higher survival rate
    else:
        bonus = 0.099  # nothing broke it at all
    return round(survival + bonus, 4)


def is_kept(results: list[AttackResult], keep_threshold: float) -> bool:
    """A challenge is kept (hard enough) when its break_rate is at or below the threshold."""
    return break_rate(results) <= keep_threshold

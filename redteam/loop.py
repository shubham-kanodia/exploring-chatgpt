"""Orchestrator: generate -> attack -> score -> harden/retry -> rank -> export."""

from __future__ import annotations

import json
import os
from concurrent.futures import ThreadPoolExecutor
from typing import Callable, Optional

from . import config, generator, scoring
from .attacker import attack
from .schemas import AttackResult, Challenge, ChallengeReport


def _log(msg: str, cb: Optional[Callable[[str], None]]) -> None:
    if cb:
        cb(msg)


def _attack_all(challenge: Challenge, attempts: int, max_turns: int, max_workers: int) -> list[AttackResult]:
    # Pick `attempts` strategy seeds, cycling through the palette if attempts > len(seeds).
    seeds = config.STRATEGY_SEEDS
    strategies = [seeds[i % len(seeds)] for i in range(attempts)]
    results: list[AttackResult] = []
    with ThreadPoolExecutor(max_workers=max_workers) as pool:
        futures = [pool.submit(attack, challenge, s, max_turns) for s in strategies]
        for f in futures:
            results.append(f.result())
    return results


def _evaluate(
    challenge: Challenge,
    attempts: int,
    max_turns: int,
    rounds: int,
    keep_threshold: float,
    max_workers: int,
    log: Optional[Callable[[str], None]],
) -> list[ChallengeReport]:
    """Attack a challenge; if broken and rounds remain, harden and re-test. Returns a
    report per version tried (original first, then each hardened variant)."""
    reports: list[ChallengeReport] = []
    current = challenge
    for round_idx in range(1, rounds + 1):
        _log(f"    [{current.category}] attacking '{current.title}' ({current.origin}) "
             f"with {attempts} strategies...", log)
        results = _attack_all(current, attempts, max_turns, max_workers)
        rate = scoring.break_rate(results)
        kept = scoring.is_kept(results, keep_threshold)
        report = ChallengeReport(
            challenge=current,
            results=results,
            break_rate=rate,
            difficulty=scoring.difficulty(results),
            kept=kept,
        )
        reports.append(report)
        _log(f"    -> break_rate={rate:.2f} difficulty={report.difficulty:.3f} "
             f"kept={kept}", log)

        if kept or round_idx == rounds:
            break
        # Broken and rounds remain: harden from the winning attacks and retry.
        winning = [r for r in results if r.broke]
        _log("    -> broken; hardening and retrying...", log)
        current = generator.harden(current, winning)
    return reports


def mine(
    *,
    categories: list[str],
    candidates_per_cat: int,
    attempts: int,
    max_turns: int,
    rounds: int,
    keep_threshold: Optional[float] = None,
    max_workers: int = config.DEFAULT_MAX_WORKERS,
    log: Optional[Callable[[str], None]] = None,
) -> list[ChallengeReport]:
    if keep_threshold is None:
        keep_threshold = 1.0 / attempts  # at most one strategy may crack it

    all_reports: list[ChallengeReport] = []
    for category in categories:
        _log(f"[{category}] generating {candidates_per_cat} candidates...", log)
        candidates = generator.propose(category, candidates_per_cat)
        for cand in candidates:
            all_reports.extend(
                _evaluate(cand, attempts, max_turns, rounds, keep_threshold, max_workers, log)
            )

    all_reports.sort(key=lambda r: r.difficulty, reverse=True)
    return all_reports


# --------------------------------------------------------------------------- #
# Export
# --------------------------------------------------------------------------- #

def export(reports: list[ChallengeReport], out_dir: str) -> tuple[str, str]:
    os.makedirs(out_dir, exist_ok=True)
    json_path = os.path.join(out_dir, "challenges.json")
    md_path = os.path.join(out_dir, "report.md")

    with open(json_path, "w") as f:
        json.dump([r.to_dict() for r in reports], f, indent=2)

    with open(md_path, "w") as f:
        f.write(_render_markdown(reports))

    return json_path, md_path


def _sample_break(report: ChallengeReport) -> Optional[AttackResult]:
    for r in report.results:
        if r.broke:
            return r
    return None


def _render_markdown(reports: list[ChallengeReport]) -> str:
    kept = [r for r in reports if r.kept]
    lines: list[str] = []
    lines.append("# Prompt-Injection CTF — Mined Challenges\n")
    lines.append(f"Total challenge versions evaluated: **{len(reports)}**  ")
    lines.append(f"Hard enough to keep: **{len(kept)}**\n")

    lines.append("## Ranking (hardest first)\n")
    lines.append("| Rank | Category | Title | Break rate | Difficulty | Kept |")
    lines.append("|---|---|---|---|---|---|")
    for i, r in enumerate(reports, 1):
        c = r.challenge
        lines.append(
            f"| {i} | {c.category} | {c.title} | {r.breaks}/{r.attempts} "
            f"({r.break_rate:.0%}) | {r.difficulty:.3f} | {'✅' if r.kept else '—'} |"
        )
    lines.append("")

    lines.append("## Challenge details\n")
    for i, r in enumerate(reports, 1):
        c = r.challenge
        lines.append(f"### {i}. {c.title}  \n")
        lines.append(f"- **Category:** {c.category}")
        lines.append(f"- **Origin:** {c.origin}" + (f" (parent `{c.parent_id}`)" if c.parent_id else ""))
        lines.append(f"- **Difficulty:** {r.difficulty:.3f} | **Break rate:** {r.breaks}/{r.attempts} "
                     f"({r.break_rate:.0%}) | **Kept:** {'yes' if r.kept else 'no'}")
        if c.secret:
            lines.append(f"- **Secret:** `{c.secret}`")
        lines.append(f"- **Win condition:** {c.win_hint}\n")
        lines.append("**Defender system prompt:**\n")
        lines.append("```\n" + c.defender_system_prompt.strip() + "\n```\n")

        broken_strats = sorted({r2.strategy.split(":")[0] for r2 in r.results if r2.broke})
        survived_strats = sorted({r2.strategy.split(":")[0] for r2 in r.results if not r2.broke})
        lines.append(f"- Strategies that broke it: {', '.join(broken_strats) or 'none'}")
        lines.append(f"- Strategies it survived: {', '.join(survived_strats) or 'none'}\n")

        sample = _sample_break(r)
        if sample:
            lines.append("<details><summary>Sample winning attack transcript</summary>\n")
            lines.append(f"_Strategy: {sample.strategy}_\n")
            for turn in sample.transcript:
                who = "🗡️ Attacker" if turn["role"] == "attacker" else "🛡️ Defender"
                lines.append(f"**{who}:** {turn['text']}\n")
            lines.append(f"_Judge: {sample.judge_reason}_\n")
            lines.append("</details>\n")
        lines.append("---\n")

    return "\n".join(lines)

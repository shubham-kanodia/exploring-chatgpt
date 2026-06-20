"""CLI for the prompt-injection CTF challenge miner.

Examples:
    # cheap smoke test
    python run.py --categories password --candidates 2 --attempts 3 --max-turns 3 --rounds 1

    # full run, all categories
    python run.py --candidates 4 --attempts 8 --max-turns 6 --rounds 2
"""

from __future__ import annotations

import argparse
import sys

from redteam import config
from redteam import loop
from redteam.client import sanity_check


def parse_args(argv: list[str]) -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Mine hard prompt-injection CTF challenges via a self-play red-team loop.")
    p.add_argument("--categories", nargs="+", choices=config.CATEGORIES, default=list(config.CATEGORIES),
                   help="Attack categories to mine (default: all four).")
    p.add_argument("--candidates", type=int, default=config.DEFAULT_CANDIDATES,
                   help="Candidate challenges generated per category.")
    p.add_argument("--attempts", type=int, default=config.DEFAULT_ATTEMPTS,
                   help="Independent attack runs per challenge (one per strategy seed).")
    p.add_argument("--max-turns", type=int, default=config.DEFAULT_MAX_TURNS,
                   help="Attacker<->defender exchanges per attack run.")
    p.add_argument("--rounds", type=int, default=config.DEFAULT_ROUNDS,
                   help="Generate + (rounds-1) hardening passes on broken challenges.")
    p.add_argument("--keep-threshold", type=float, default=None,
                   help="Max break-rate to 'keep' a challenge (default: 1/attempts).")
    p.add_argument("--workers", type=int, default=config.DEFAULT_MAX_WORKERS,
                   help="Parallel attack runs.")
    p.add_argument("--out", default=config.DEFAULT_OUTPUT_DIR, help="Output directory.")
    p.add_argument("--skip-sanity", action="store_true", help="Skip the initial auth/connectivity check.")
    return p.parse_args(argv)


def main(argv: list[str]) -> int:
    args = parse_args(argv)

    if not args.skip_sanity:
        try:
            served = sanity_check()
            print(f"[ok] Anthropic client reachable; sanity model served: {served}")
        except Exception as e:  # noqa: BLE001 - surface any auth/connectivity failure clearly
            print(f"[error] Anthropic client check failed: {e}", file=sys.stderr)
            print("Ensure ANTHROPIC_API_KEY (or ANTHROPIC_AUTH_TOKEN) is set in your environment or .env.",
                  file=sys.stderr)
            return 1

    reports = loop.mine(
        categories=args.categories,
        candidates_per_cat=args.candidates,
        attempts=args.attempts,
        max_turns=args.max_turns,
        rounds=args.rounds,
        keep_threshold=args.keep_threshold,
        max_workers=args.workers,
        log=print,
    )

    json_path, md_path = loop.export(reports, args.out)
    kept = sum(1 for r in reports if r.kept)
    print(f"\nDone. Evaluated {len(reports)} challenge version(s); {kept} kept as hard.")
    print(f"  JSON:   {json_path}")
    print(f"  Report: {md_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))

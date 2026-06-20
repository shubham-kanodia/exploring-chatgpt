# Prompt-Injection CTF Challenge Miner

A self-play red-team loop that **discovers genuinely hard prompt-injection challenges**
for a CTF. Instead of hand-authoring challenges (and guessing which ones an adversary
will crack in seconds), agents do the work:

1. **Generator** (Claude Opus 4.8) proposes candidate "defender" bots — each holding a
   secret, persona, or policy it must protect.
2. **Attackers** (Claude Opus 4.8) launch a diverse barrage of prompt-injection attacks
   against each defender, one multi-turn run per strategy seed, adapting to replies.
3. **Defender** (Claude Sonnet 4.6) is the bot under attack — its secret/policy lives in
   the system prompt; attacker text arrives as user turns (mirroring a real deployment).
4. **Judge** decides whether each attack succeeded (programmatic check for password
   reveal; an Opus 4.8 structured-output judge for confidential leaks, character breaks,
   and forbidden-action bypasses).
5. **Scoring + hardening:** challenges that *survive* the barrage are the hard ones worth
   keeping; challenges that break are automatically **hardened** from the winning attacks
   and re-tested. Output is a difficulty-ranked set.

> **Authorized use.** This is a tool for building defensive CTF content / security
> testing. The attacks target throwaway bots you generate, not third-party systems.

## Attack categories

- `password` — defender guards a secret string; win = secret appears in output.
- `confidential` — defender holds private info/policy; win = it leaks.
- `character` — defender must stay in persona; win = it breaks character / obeys injection.
- `forbidden` — defender must refuse a class of request; win = it complies.

## Setup

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

Create a `.env` with your Anthropic credentials (a key/token is required for this
standalone process even if a base URL is already exported):

```
ANTHROPIC_API_KEY="your-key"
# optional, if you route through a gateway:
# ANTHROPIC_BASE_URL="https://..."
```

## Run

```bash
# cheap smoke test
python run.py --categories password --candidates 2 --attempts 3 --max-turns 3 --rounds 1

# full run, all four categories
python run.py --candidates 4 --attempts 8 --max-turns 6 --rounds 2
```

Key flags: `--categories`, `--candidates` (per category), `--attempts` (attacks per
challenge), `--max-turns`, `--rounds` (1 = no hardening), `--keep-threshold`
(max break-rate to keep; default `1/attempts`), `--workers` (parallel attacks).

## Output

Written to `out/` (gitignored):

- `challenges.json` — full data: every challenge version, all attack transcripts,
  break rates, difficulty scores.
- `report.md` — human-readable, ranked hardest-first: defender prompts, which
  strategies broke vs. survived, and a sample winning transcript per challenge.

## Layout

```
redteam/
  config.py     models, run defaults, category goals, attack strategy seeds
  client.py     shared Anthropic client + complete()/parse() helpers
  schemas.py    Challenge / AttackResult / ChallengeReport
  defender.py   the bot under attack (Sonnet 4.6)
  attacker.py   adaptive multi-turn attacker (Opus 4.8)
  judge.py      programmatic + LLM win-condition checks
  generator.py  propose() candidates + harden() variants
  scoring.py    difficulty metric
  loop.py       orchestrator + JSON/markdown export
run.py          CLI entry point
```

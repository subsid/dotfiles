---
name: model-rank
description: Rank current language models for a task profile (general, finance, research, learning) from published Artificial Analysis benchmark scores. Use when the user asks which model is best, what top models are available, how open-weight models compare to frontier, or wants a shortlist before changing `defaultModel` in pi settings.
---

# Rank models

Consolidates published benchmark scores into one ranked table. Runs no
benchmarks. Deterministic: same snapshot in, same ranking out.

## Workflow

1. Print the ranking for the profile that matches the request:

```bash
~/.agents/skills/model-rank/scripts/rank.py --profile finance --top 20
```

Profiles: `general`, `finance`, `research`, `learning`. Show the available
profiles and their weights with `--list-profiles`.

2. Add `--open-only` when the user cares about weights they can host. On the
   default run the `open` column already flags each row.

3. Refresh the snapshot when it is more than 30 days old (the script warns), or
   when the user asks for "current" numbers:

```bash
# export AA_API_KEY first; the script reads it from the environment
~/.agents/skills/model-rank/scripts/rank.py --refresh --profile finance
```

4. Audit the open/closed backlog when the user asks which open-weight models are
   worth watching, or after a `--refresh`:

```bash
~/.agents/skills/model-rank/scripts/rank.py --open-audit --profile finance
```

This lists base models with no classification yet, highest-scoring first, with
slugs. Nothing publishes an authoritative open-weights flag on the free tier, so
new models land in this list rather than being guessed at.

5. For programmatic use, or when the caller needs every field, add `--json`.

## Reading the output

| Column | Meaning |
| --- | --- |
| `score` | Weighted percentile across the profile's indices, 0-100 |
| `Intel`, `Fin`, `Econ`, `Strat`, `Eng`, `Legal`, `Med` | Raw Artificial Analysis index scores (0-100), `-` = not measured |
| `open` | `yes` only when the slug matches the `open_weight_slugs` allowlist in `profiles.yaml`; unlisted models print `no` |
| `$in/$out` | USD per 1M input/output tokens, `-` = unpublished |
| `*` after score | Model lacks an index the profile weights; weights renormalised over what it has |

Scores are percentiles within the current snapshot pool, not absolute
capability. A `score` of 99 means top of the field today, not a fixed standard.

## Limits — state these when reporting

- Artificial Analysis indices are composites. They correlate with the work, but
  no index measures ledger arithmetic, 10-K reading, or paper comprehension
  directly. `research` and `learning` are documented proxies.
- No benchmark measures teaching quality. For tutoring questions, rank gives
  content accuracy only; say so and recommend trying the model.
- Effort variants collapse to the best per base model unless `--all-variants`
  is passed. Prices are per-effort-level and differ.
- The `open` flag is a curated allowlist, not a lookup. Labs mix open and closed
  releases — Meta's Muse Wonder is closed while Muse Spark Open is open, Alibaba
  keeps Qwen4-Max API-only, MiniMax M4 shipped without weights. An unlisted open
  model shows `no` until its slug is added to `profiles.yaml`. Never infer
  openness from the creator.
- `--open-audit` is the only honest path to keeping that list current. Run it, do
  not trust a silent `no`.
- Ignore SEO leaderboard sites (`benchlm.ai`, `benchleader.com`, `llm-stats.com`,
  `llmleaderboard.com`). This skill reads Artificial Analysis, which is
  authoritative. For finance filings work, mention FinanceBench and GDPval as the
  task-specific evidence behind the finance index.

## Changing the ranking

- Edit `scripts/profiles.yaml` to reweight or add a profile. Available indices
  are listed at the top of that file. Unknown index names fail loudly.
- Reclassify an open/closed mistake by editing `open_weight_slugs` (slug
  substrings, default closed) or `closed_overrides` in `profiles.yaml`. Do not
  edit the API payload.
- `audit_ignore_creators` hides labs that ship no weights from `--open-audit`. It
  only suppresses audit noise and never classifies: a slug match still wins.
- `scripts/snapshot.json` is the committed cache. Regenerate with `--refresh`;
  do not hand-edit it.

## Tests

```bash
cd ~/.agents/skills/model-rank && python3 -m pytest scripts/tests -q
```

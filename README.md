# RuleForge

SFT data gatekeeper with layered signal/policy rules and fixture-as-contract CI.

See [`docs/superpowers/specs/2026-05-12-ruleforge-design.md`](docs/superpowers/specs/2026-05-12-ruleforge-design.md)
for the full design, and [`docs/PHASE1-RELEASE.md`](docs/PHASE1-RELEASE.md)
for what is in / not in the Phase-1 MVP.

## Install (dev)

```bash
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
```

## Run tests

```bash
pytest
```

## Scan a dataset

`scan` is the gatekeeper. Point it at a directory of `*.jsonl` shards.

```bash
ruleforge scan path/to/jsonl_dir --out path/to/out --status shadow_inclusive
```

Outputs land in `path/to/out/run_<id>/`:

- `verdicts.parquet` — one row per sample (`sample_id`, `verdict`, `reject_codes`, `evidences`)
- `facts.parquet` — one row per `(sample, signal)` fact
- `hit_counts.json` — per-signal / per-reject-code aggregate counts
- `passed/*.jsonl` / `rejected/*.jsonl` / `errors/*.jsonl` — routed samples
- `done.txt` — checkpoint of shards fully consumed

Useful flags:

- `--status enforce_only` — only rules marked `enforce` participate
- `--status shadow_inclusive` — `enforce` + `shadow` (recommended for dev)
- `--dry-run` — emit verdicts/facts but skip the passed/rejected jsonl writes
- `--workers N` — reserved for Phase-2 multiprocessing

## Verify the rule registry

`verify` is a fast loader sanity check (no samples needed). It confirms every
`meta.yaml` has a registered rule and vice-versa.

```bash
ruleforge verify
ruleforge verify --rule pol.format.empty_assistant
```

Exit code `0` on success, `2` if a named rule is missing.

## Explain a single sample

```bash
ruleforge explain path/to/shard.jsonl <sample_id>
```

Prints the verdict, every signal's value + version hash, and (on reject) the
list of reject codes with evidences.

## Status

Phase 1 MVP — no LLM copilot yet. The `new-rule`, `promote`, and
`fixtures --mine` commands plus the multiprocessing branch are tracked in
[`docs/PHASE1-RELEASE.md`](docs/PHASE1-RELEASE.md).

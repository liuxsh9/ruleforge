# Phase-1 Release Checklist

This document enumerates what shipped in the RuleForge Phase-1 MVP, and what
was explicitly deferred to Phase 2.

## In Phase 1

- **Engine**: signal/policy decorators, registry, DAG with topo sort, lazy
  evaluation, per-rule exception isolation, shadow/enforce status filtering.
- **Models**: `Sample` / `Message` / `MetaInfo` with `extra="allow"`,
  `Verdict` / `Reject` / `Evidence`, `FactBag` (frozen, content-hashable).
- **Rule layout**: one folder per rule under `ruleforge/rules/{signals,policies}`,
  `rule.py` + `meta.yaml` + `fixtures/{pos,neg}/*.json`.
- **Loader**: walks the rules tree, imports rules, cross-checks meta vs registry.
- **Fixture-as-contract CI**: generic loader (`tests/rules/test_all_fixtures.py`)
  runs every rule against every fixture and enforces a minimum count.
- **MVP rule library**: 12 signals + 6 policies, all with positive and negative
  fixtures.
- **IO**: streaming shard reader with per-line parse-error isolation,
  `RunWriter` (passed/rejected/errors routing + `done.txt` checkpoint),
  `FactStore` (verdicts + facts parquet, hit counts).
- **CLI**: `ruleforge scan`, `ruleforge verify`, `ruleforge explain`.
- **Smoke E2E**: `tests/e2e/test_smoke.py` runs `scan` against a 10-sample
  fixture covering language mismatch, empty/whitespace assistant, code outside
  fence (with and without user override), structural assistant-missing, and
  reasoning-leak prefix.

## Not in Phase 1 — tracked for Phase 2

- **LLM copilot `new-rule`** — AI drafting of `rule.py` + initial fixtures from
  a natural-language description.
- **LLM judge `promote`** — shadow→enforce precision attestation that samples
  the shadow population and asks a judge to confirm the reject calls.
- **`fixtures --mine`** — LLM-assisted fixture mining from `facts.parquet`
  (find high-signal samples that should become positive/negative fixtures).
- **Lineage append** — `fact_store` is the scaffolding; the per-run
  `reports/lineage.jsonl` rollup + `grep rule_id` history view is deferred.
- **Multi-process shard parallelism** — `scan --workers N` is currently a
  reserved flag; the `multiprocessing.Pool` branch is not wired.
- **`fpr_bound` (ε) enforcement** — `meta.yaml` currently documentation-only;
  promotion gate is unimplemented.
- **Fixture minimums** — currently defaulting to `3 pos / 3 neg` per rule via
  `RULEFORGE_MIN_POS_FIXTURES` / `RULEFORGE_MIN_NEG_FIXTURES`. Spec target is
  `20 / 20` for signals and `10 / 10` for policies; raise in CI before Phase 2.

## Pre-Phase-2 hardening todos

- [ ] Bump `RULEFORGE_MIN_POS_FIXTURES` / `RULEFORGE_MIN_NEG_FIXTURES` to spec
      values (signal 20/20, policy 10/10) and commit the env override in CI.
- [ ] Wire `FactStore` to also append to `run_dir/reports/lineage.jsonl` so the
      `grep rule_id` history view works across runs.
- [ ] Implement the `multiprocessing.Pool` branch in `scan` for `--workers > 1`.
- [ ] Stub `new-rule` / `promote` / `fixtures` sub-commands in
      `ruleforge/cli.py` with docstrings + `NotImplementedError`, so the public
      surface matches the spec.
- [ ] Acceptance gate for promote: per-rule shadow precision threshold + audit
      trail in `meta.yaml`.

## Smoke-test coverage matrix (`tests/e2e/fixtures/smoke.jsonl`)

| sample_id | scenario | expected verdict | reject code (if any) |
|---|---|---|---|
| `smoke_01` | clean zh user + zh assistant | `pass` | — |
| `smoke_02` | clean en user + en assistant | `pass` | — |
| `smoke_03` | zh user, en assistant, no english request | `reject` | `pol.lang.zh_user_en_assistant` |
| `smoke_04` | zh user "请用英文回答…" + en assistant | `pass` | — |
| `smoke_05` | assistant content with surrounding whitespace | `reject` | `pol.format.surrounding_ws` |
| `smoke_06` | assistant content empty string | `reject` | `pol.format.empty_assistant` |
| `smoke_07` | assistant has bare code, user did not ask no-fence | `reject` | `pol.format.code_outside_fence` |
| `smoke_08` | assistant has bare code, user asked "no markdown, plain text only" | `pass` | — |
| `smoke_09` | conversation ends with `user` role (no trailing assistant) | `reject` | `pol.structure.assistant_missing` |
| `smoke_10` | assistant starts with `"Let me think step by step…"` | `reject` | `pol.format.reasoning_leaked_into_content` |

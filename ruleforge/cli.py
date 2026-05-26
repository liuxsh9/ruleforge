from __future__ import annotations

import getpass
import json
import time
import uuid
from pathlib import Path
from typing import Optional

import typer

from ruleforge.core.engine import Engine, Mode, RuleSet
from ruleforge.core.fact_store import FactStore
from ruleforge.core.loader import load_rules_from_dir
from ruleforge.io.reader import ParseError, iter_shards
from ruleforge.io.writer import RunWriter

app = typer.Typer(help="RuleForge — SFT data gatekeeper")

_RULES_PKG_DIR = Path(__file__).resolve().parent / "rules"


def _load_rules():
    return load_rules_from_dir(_RULES_PKG_DIR)


@app.command()
def scan(
    input_dir: Path = typer.Argument(..., exists=True, file_okay=False),
    out: Path = typer.Option(..., "--out", help="Output directory for the run."),
    mode: str = typer.Option(
        "enforce_only", help="'enforce_only' or 'shadow_inclusive'"
    ),
    dry_run: bool = typer.Option(False, "--dry-run"),
    workers: int = typer.Option(1, "--workers", min=1, max=32),
) -> None:
    if workers != 1:
        typer.echo(
            f"warning: --workers={workers} ignored; multi-process scan is "
            "deferred to Phase 2. Proceeding single-process.",
            err=True,
        )
    if mode not in {"enforce_only", "shadow_inclusive"}:
        raise typer.BadParameter(
            f"mode must be 'enforce_only' or 'shadow_inclusive', got {mode!r}",
            param_hint="--mode",
        )
    run_id = f"r_{int(time.time())}_{uuid.uuid4().hex[:6]}"
    run_dir = out / f"run_{run_id}"
    run_dir.mkdir(parents=True, exist_ok=True)

    loaded = _load_rules()
    rs = RuleSet.from_registry(meta_index=loaded.meta_index)
    mode_typed: Mode = "shadow_inclusive" if mode == "shadow_inclusive" else "enforce_only"
    eng = Engine(rs, mode=mode_typed)
    store = FactStore(run_dir)
    writer = RunWriter(run_dir, dry_run=dry_run)

    n_pass = n_reject = n_err = 0
    current_shard: Path | None = None
    for item, shard, ln in iter_shards(input_dir):
        if current_shard is not None and shard != current_shard:
            writer.mark_shard_done(current_shard)
        current_shard = shard

        if isinstance(item, ParseError):
            writer.emit_error(item)
            n_err += 1
            continue

        try:
            result = eng.run(item, source_path=str(shard), line_no=ln)
        except Exception as exc:  # defensive
            writer.emit_error(
                ParseError(shard, ln, "", f"engine: {exc}")
            )
            n_err += 1
            continue

        store.record(result, eng.last_facts())
        writer.emit(item, shard, result)
        if result.verdict == "pass":
            n_pass += 1
        else:
            n_reject += 1

    if current_shard is not None:
        writer.mark_shard_done(current_shard)
    writer.close()
    store.close()

    typer.echo(
        f"pass={n_pass} reject={n_reject} err={n_err} run_dir={run_dir}"
    )


@app.command()
def verify(rule: Optional[str] = typer.Option(None, "--rule")) -> None:
    loaded = _load_rules()
    sig_ids = set(loaded.signals)
    pol_ids = set(loaded.policies)
    meta_ids = set(loaded.meta_index)
    assert sig_ids | pol_ids == meta_ids, (
        f"meta/registry mismatch: only in registry={(sig_ids | pol_ids) - meta_ids}, "
        f"only in meta={meta_ids - (sig_ids | pol_ids)}"
    )
    if rule is not None and rule not in meta_ids:
        typer.echo(f"rule {rule!r} not found", err=True)
        raise typer.Exit(code=2)
    typer.echo(
        f"OK: {len(sig_ids)} signals, {len(pol_ids)} policies loaded."
    )


@app.command()
def explain(
    input_path: Path = typer.Argument(
        ..., exists=True, dir_okay=True, file_okay=True
    ),
    sample_id: str = typer.Argument(...),
) -> None:
    loaded = _load_rules()
    rs = RuleSet.from_registry(meta_index=loaded.meta_index)
    eng = Engine(rs, mode="shadow_inclusive")

    search_dir = input_path if input_path.is_dir() else input_path.parent
    target = None
    for item, shard, ln in iter_shards(search_dir):
        if isinstance(item, ParseError):
            continue
        if not input_path.is_dir() and shard != input_path:
            continue
        try:
            sid = item.sample_id(str(shard), ln)
        except ValueError:
            continue
        if sid == sample_id:
            target = (item, shard, ln)
            break

    if target is None:
        typer.echo(
            f"sample_id {sample_id!r} not found under {input_path}", err=True
        )
        raise typer.Exit(code=2)

    sample, shard, ln = target
    result = eng.run(sample, source_path=str(shard), line_no=ln)
    facts = eng.last_facts()

    typer.echo(f"sample_id: {sample_id}")
    typer.echo(f"verdict: {result.verdict}")
    typer.echo("facts:")
    for sig_id, value in sorted(facts.items()):
        sv = facts.signal_version(sig_id)
        sv_disp = sv[:8] if isinstance(sv, str) else str(sv)
        typer.echo(f"  {sig_id} = {value!r}  (sv={sv_disp})")
    if result.verdict == "reject":
        typer.echo("reject_codes: " + ", ".join(result.reject_codes))
        for ev in result.evidences:
            typer.echo(f"  - {json.dumps(ev.model_dump(), ensure_ascii=False)}")


@app.command(name="new-rule")
def new_rule_cmd(
    intent: str = typer.Argument(
        ..., help="Natural-language description of the rule to draft."
    ),
    owner: str = typer.Option(
        None, "--owner", help="Author for meta.yaml (defaults to $USER)."
    ),
    max_retries: int = typer.Option(
        3, "--max-retries", min=1, max=10, help="LLM retry budget on validator errors."
    ),
    rules_root: Path = typer.Option(
        None,
        "--rules-root",
        help="Where to write the new rule. Defaults to ruleforge/rules/.",
    ),
) -> None:
    """Draft a new rule via LLM (Phase 2 copilot).

    Configure the LLM via:
        RULEFORGE_LLM_BASE_URL, RULEFORGE_LLM_API_KEY, RULEFORGE_LLM_MODEL.

    The LLM's output is validated by the AST sandbox + Pydantic meta loader.
    On validation failure the orchestrator feeds the errors back to the LLM
    (up to --max-retries). On success the rule is written to disk with
    empty fixtures/{pos,neg}/ directories ready for hand-curated examples.
    """
    # Imported lazily so `ruleforge --help` doesn't require the openai dep.
    from ruleforge.core.llm import LLMError, env_client
    from ruleforge.core.new_rule import NewRuleError, draft_new_rule

    if rules_root is None:
        rules_root = _RULES_PKG_DIR
    if owner is None:
        owner = getpass.getuser()

    try:
        client = env_client()
    except LLMError as e:
        typer.echo(f"LLM client config error: {e}", err=True)
        raise typer.Exit(code=2)

    typer.echo(
        f"Drafting rule for intent: {intent!r} (owner={owner}, retries={max_retries})…"
    )
    try:
        result = draft_new_rule(
            intent=intent,
            client=client,
            owner=owner,
            rules_root=rules_root,
            max_retries=max_retries,
        )
    except NewRuleError as e:
        typer.echo(f"new-rule failed: {e}", err=True)
        raise typer.Exit(code=1)

    typer.echo(
        f"OK: drafted {result.rule_id} ({result.kind}) in "
        f"{result.attempts} attempt(s) → {result.rule_dir}"
    )
    typer.echo(
        "Next: add ≥3 pos/ and ≥3 neg/ fixtures, then `ruleforge verify --rule "
        f"{result.rule_id}`."
    )

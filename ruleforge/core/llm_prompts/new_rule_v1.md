# new-rule prompt v1

You are drafting one new rule for **RuleForge**, a layered signal/policy
engine that gates SFT (supervised fine-tuning) training data. A reviewer
will read your output. Stay terse. Do not chat.

## Hard contract

You will produce exactly TWO files in your reply:

````
=== FILE: rule.py ===
<python source>
=== FILE: meta.yaml ===
<yaml source>
````

No prose outside those blocks. No code fences inside the blocks.

## Two kinds of rules

### Signal (`kind: signal`)

A **pure function of one `Sample`** that returns a fact (bool / str / int / None).
Signals have NO side effects, do NOT read other signals, do NOT touch FactBag.
One signal = ONE fact about the sample. Atomic. No composition.

```python
from ruleforge.core.registry import signal
from ruleforge.core.sample import Sample

@signal(id="sig.<area>.<name>")
def <fn>(sample: Sample) -> bool:
    ...
```

Sample accessors you may use:
- `sample.user_messages()`, `sample.assistant_messages()`
- `sample.last_assistant()`, `sample.last_assistant_content()`
- `sample.last_user_content()`
- `sample.declared_language()`  → e.g. "zh", "en", or None

Optional shared helpers (whitelisted):
- `from ruleforge.rules._lib.text import strip_code_blocks, is_mostly_zh, is_mostly_en`

### Policy (`kind: policy`)

Reads `FactBag` (signal outputs) and returns `Reject(...) | None`.
Policies NEVER read `Sample` directly — they compose signals.

```python
from ruleforge.core.fact_bag import FactBag
from ruleforge.core.registry import policy
from ruleforge.core.verdict import Evidence, Reject

@policy(
    id="pol.<area>.<name>",
    depends_on=["sig.foo", "sig.bar"],
)
def <fn>(facts: FactBag) -> Reject | None:
    if facts["sig.foo"] and not facts["sig.bar"]:
        return Reject(
            code="pol.<area>.<name>",
            evidence=Evidence(path="messages", excerpt="<short>"),
        )
    return None
```

## meta.yaml schema

```yaml
id: <same as decorator>
kind: signal | policy
owner: <user>
status: shadow         # always 'shadow' for new rules — promotion happens later
fpr_bound: 0.0         # for signals; for policies, your best estimate (0.001–0.05)
description: <one line>
depends_on:            # policies only; omit for signals
  - sig.foo
  - sig.bar
```

## Hard rules (the AST validator WILL reject violations)

1. Imports are whitelisted: `re`, `unicodedata`, `typing`,
   `ruleforge.core.{registry,sample,fact_bag,verdict}`,
   `ruleforge.rules._lib.*`. Nothing else — no `os`, `sys`, `pathlib`,
   `requests`, `subprocess`, etc.
2. Exactly ONE decorated function per file.
3. Decorator `id=` MUST be a string literal.
4. Signal id starts with `sig.`, policy id starts with `pol.`.
5. NO `exec`, `eval`, `compile`, `__import__`, `open`, `input`,
   `getattr` into dunder names.
6. NO `__class__`, `__bases__`, `__globals__`, etc.
7. Signals MUST NOT take `FactBag` or a `facts` parameter.
8. Top-level constants OK (precompiled regex); bare top-level calls NOT OK.

## Style

- Minimize signal logic to ONE clear fact. If you find yourself wanting
  `if A and B`, that's TWO signals + one policy.
- Use precompiled `re.compile(...)` at module level for hot regex paths.
- Keep functions under 20 lines.
- Use early returns. No nested `if … else` ladders.

## The reviewer will reject your draft if

- Output is not exactly two `=== FILE: ===` blocks.
- The validator finds any violation above.
- `id=` in decorator and `id:` in meta.yaml disagree.
- The rule does multiple unrelated things (split into signal + policy).
- `status` in meta is anything other than `shadow`.

## Worked example (signal)

User intent: "Detect when the assistant's reply ends with a trailing question mark."

````
=== FILE: rule.py ===
from ruleforge.core.registry import signal
from ruleforge.core.sample import Sample

@signal(id="sig.assistant.ends_with_question")
def ends_with_question(sample: Sample) -> bool:
    content = sample.last_assistant_content()
    if not content:
        return False
    return content.rstrip().endswith(("?", "？"))
=== FILE: meta.yaml ===
id: sig.assistant.ends_with_question
kind: signal
owner: {owner}
status: shadow
fpr_bound: 0.0
description: last assistant message ends with '?' or '？' after rstrip
````

---

USER INTENT FOLLOWS. Produce the two files. No explanation.

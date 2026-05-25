# RuleForge MVP Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 交付一个可扫描 stepfun2pangu 风格 SFT JSONL、按 signal+policy 分层规则判定 pass/reject、带 fixture-as-contract 的 CI 门槛、可流式处理 shard、可对单样本 explain 的 gatekeeper。Phase 1 不接 LLM(new-rule/promote 推到 Phase 2)。

**Architecture:** 分层 Signal/Policy 引擎。Signal 是 `Sample → value` 纯函数,Policy 是 `FactBag → Verdict|None` 的 predicate。引擎按依赖闭包懒执行 signals,遍历 policies 聚合 reject。规则在文件系统中以"一条规则一个文件夹"方式组织,代码/元数据/fixture 同住;CI 通过通用 fixture 加载器对所有规则跑精度合约。

**Tech Stack:** Python 3.11+, Typer (CLI), Pydantic v2 (数据模型), PyYAML (meta.yaml), pytest, polars 或 pyarrow+pandas (parquet), multiprocessing (shard 并行)。不引入重型 NLP 依赖。

**Spec:** [docs/superpowers/specs/2026-05-12-ruleforge-design.md](../specs/2026-05-12-ruleforge-design.md)

---

## 文件结构(本 plan 会建立的完整布局)

```
ruleforge/
├── .gitignore
├── pyproject.toml
├── README.md
├── ruleforge/
│   ├── __init__.py
│   ├── cli.py                          # Typer CLI 入口
│   ├── core/
│   │   ├── __init__.py
│   │   ├── sample.py                   # Sample/Message/MetaInfo Pydantic 模型 + 访问器
│   │   ├── verdict.py                  # Evidence / Reject / SampleResult
│   │   ├── fact_bag.py                 # FactBag 冻结字典
│   │   ├── registry.py                 # @signal/@policy 装饰器 + 全局注册表
│   │   ├── meta.py                     # RuleMeta Pydantic 模型 + meta.yaml 加载器
│   │   ├── engine.py                   # Engine: run(sample) -> SampleResult
│   │   ├── loader.py                   # 递归 import ruleforge.rules,触发注册
│   │   ├── fact_store.py               # parquet 落盘:verdicts / facts / lineage
│   │   └── errors.py                   # 异常类型
│   ├── io/
│   │   ├── __init__.py
│   │   ├── reader.py                   # jsonl shard 流式读取,parse 错误隔离
│   │   └── writer.py                   # 输出目录结构 + 断点续跑
│   └── rules/
│       ├── __init__.py
│       ├── signals/
│       │   ├── __init__.py
│       │   ├── lang_user_final_is_zh/
│       │   ├── lang_assistant_final_is_en/
│       │   ├── lang_assistant_final_is_zh/
│       │   ├── assistant_content_empty/
│       │   ├── assistant_surrounding_ws/
│       │   ├── assistant_has_code_looking_blocks/
│       │   ├── assistant_code_outside_fence/
│       │   ├── user_asked_no_fence/
│       │   └── user_asked_english_reply/
│       └── policies/
│           ├── __init__.py
│           ├── lang_zh_user_en_assistant/
│           ├── format_empty_assistant/
│           ├── format_surrounding_ws/
│           ├── format_code_outside_fence/
│           ├── format_reasoning_leaked_into_content/
│           └── structure_assistant_missing/
└── tests/
    ├── __init__.py
    ├── core/
    │   ├── test_sample.py
    │   ├── test_verdict.py
    │   ├── test_fact_bag.py
    │   ├── test_registry.py
    │   ├── test_meta.py
    │   ├── test_engine.py
    │   ├── test_loader.py
    │   └── test_fact_store.py
    ├── io/
    │   ├── test_reader.py
    │   └── test_writer.py
    ├── rules/
    │   ├── conftest.py                 # fixture 自动发现与参数化
    │   └── test_all_fixtures.py        # 通用规则 fixture 加载器
    ├── e2e/
    │   ├── fixtures/
    │   │   └── smoke.jsonl             # 10 条精挑样本
    │   └── test_scan_e2e.py
    └── conftest.py                     # 项目级 pytest 配置
```

**Task 分组与依赖**:

```
Task 0  脚手架 (repo / pyproject / gitignore / 空包结构)
  └─ Task 1  Sample 模型 & 访问器
       └─ Task 2  Verdict / FactBag
            └─ Task 3  RuleMeta & meta.yaml 加载器
                 └─ Task 4  Registry & 装饰器
                      └─ Task 5  Engine 单样本
                           └─ Task 6  Rule 文件夹布局 & loader
                                └─ Task 7  通用 fixture 加载器(CI 的心脏)
                                     └─ Task 8~16  9 条 signal(每条一个 task)
                                          └─ Task 17~22 6 条 policy(每条一个 task)
                                               └─ Task 23 IO:reader
                                                    └─ Task 24 IO:writer + 输出目录
                                                         └─ Task 25 fact_store (parquet)
                                                              └─ Task 26 CLI: scan / verify / explain
                                                                   └─ Task 27 E2E smoke test
                                                                        └─ Task 28 README / Phase-1 release 清单
```

每个 task 内部遵循 TDD:先写失败测试 → 看到失败 → 最小实现 → 跑通 → commit。

---

### Task 0: 项目脚手架

**Files:**
- Create: `.gitignore`
- Create: `pyproject.toml`
- Create: `README.md`
- Create: `ruleforge/__init__.py`
- Create: `ruleforge/core/__init__.py`
- Create: `ruleforge/io/__init__.py`
- Create: `ruleforge/rules/__init__.py`
- Create: `ruleforge/rules/signals/__init__.py`
- Create: `ruleforge/rules/policies/__init__.py`
- Create: `tests/__init__.py`
- Create: `tests/conftest.py`
- Create: `tests/core/__init__.py`
- Create: `tests/io/__init__.py`
- Create: `tests/rules/__init__.py`
- Create: `tests/e2e/__init__.py`
- Create: `tests/e2e/fixtures/.gitkeep`

- [ ] **Step 1: 初始化 git(若 .git 已残留请先清除)**

```bash
cd /Users/lxs/code/ruleforge
[ -d .git ] || git init
git config user.email "lxs@local"
git config user.name "lxs"
```

预期:`.git/` 存在,`git status` 可运行。

- [ ] **Step 2: 写 .gitignore**

```
__pycache__/
*.pyc
.pytest_cache/
.venv/
.env
*.egg-info/
build/
dist/
.DS_Store
reports/run_*/
```

- [ ] **Step 3: 写 pyproject.toml**

```toml
[project]
name = "ruleforge"
version = "0.1.0"
description = "SFT data quality gatekeeper with signal/policy rule layers"
requires-python = ">=3.11"
dependencies = [
    "pydantic>=2.6",
    "typer>=0.12",
    "pyyaml>=6.0",
    "pyarrow>=15.0",
    "polars>=0.20",
]

[project.optional-dependencies]
dev = ["pytest>=8.0", "pytest-xdist>=3.5"]

[project.scripts]
ruleforge = "ruleforge.cli:app"

[build-system]
requires = ["setuptools>=68"]
build-backend = "setuptools.build_meta"

[tool.setuptools.packages.find]
include = ["ruleforge*"]

[tool.pytest.ini_options]
testpaths = ["tests"]
python_files = ["test_*.py"]
addopts = "-q"
```

- [ ] **Step 4: 写最小 README.md**

```markdown
# RuleForge

SFT data gatekeeper — layered signal/policy rules with fixture-as-contract CI.

See `docs/superpowers/specs/2026-05-12-ruleforge-design.md` for the design.

## Quickstart

```bash
pip install -e ".[dev]"
pytest -q
```
```

- [ ] **Step 5: 创建空 `__init__.py` 们**

每个空文件就是空文件(0 字节也行,但 Python 解释器只看存在与否)。`tests/conftest.py` 写一个空文件即可。`tests/e2e/fixtures/.gitkeep` 同理(只是占位让 git 跟踪空目录)。

- [ ] **Step 6: 安装并验证**

```bash
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
pytest
```

预期:pytest 输出 "no tests ran",exit code 5(no tests collected,正常)。

- [ ] **Step 7: 首次 commit**

```bash
git add -A
git commit -m "chore: project scaffolding"
```

<!-- END_OF_TASK_0 -->

---

## 关于 fixture 下界(Phase 1 取舍)

Spec §5.2 要求 signal ≥20 正/负、policy ≥10 正/负。Phase 1 MVP 没有 `fixtures --mine`,凑这么多 fixture 不现实。本 plan 的取舍:

- 引入环境变量 `RULEFORGE_MIN_POS_FIXTURES`(默认 3)和 `RULEFORGE_MIN_NEG_FIXTURES`(默认 3)。
- 默认 3+3 让 Phase 1 端到端走通。
- 上线/Phase 2 之前在 CI 里把变量改回 `20`(signal)/ `10`(policy);当时若 fixture 不达标,CI 自然 block,逼着补齐。
- meta.yaml 不变,fixture 下界是 CI 的可配项,不是规则属性。

每条规则的 Phase 1 fixture 量:**3 pos + 3 neg**。每条 fixture 都是一个完整的 Sample JSON + 一份 `reason.md`。

---

### Task 1: Sample / Message / MetaInfo 模型与访问器

**Files:**
- Create: `ruleforge/core/sample.py`
- Test: `tests/core/test_sample.py`

- [ ] **Step 1: 写失败测试 `tests/core/test_sample.py`**

```python
import pytest
from ruleforge.core.sample import Sample


def _make(messages, meta=None):
    return Sample.model_validate({
        "version": "2.0.0",
        "meta_info": meta or {"language": "zh"},
        "messages": messages,
    })


def test_parses_minimal_sample():
    s = _make([{"role": "user", "content": "hi"}])
    assert s.messages[0].role == "user"
    assert s.meta_info.language == "zh"


def test_extra_fields_allowed_on_meta_info():
    s = Sample.model_validate({
        "version": "2.0.0",
        "meta_info": {"language": "en", "wildly_new_field": {"x": 1}},
        "messages": [{"role": "user", "content": "a"}],
    })
    assert s.meta_info.model_extra == {"wildly_new_field": {"x": 1}}


def test_extra_fields_allowed_on_message():
    s = Sample.model_validate({
        "version": "2.0.0",
        "meta_info": {},
        "messages": [{"role": "assistant", "content": "ok",
                      "weight": 1, "future_flag": True}],
    })
    assert s.messages[0].model_extra == {"future_flag": True}


def test_last_assistant_content_returns_last_assistant():
    s = _make([
        {"role": "user", "content": "q1"},
        {"role": "assistant", "content": "a1"},
        {"role": "user", "content": "q2"},
        {"role": "assistant", "content": "a2"},
    ])
    assert s.last_assistant_content() == "a2"


def test_last_assistant_content_ignores_tool_messages():
    s = _make([
        {"role": "user", "content": "q"},
        {"role": "assistant", "content": "thinking"},
        {"role": "tool", "content": "tool-output", "tool_call_id": "t1"},
    ])
    assert s.last_assistant_content() == "thinking"


def test_last_assistant_content_none_when_missing():
    s = _make([{"role": "user", "content": "q"}])
    assert s.last_assistant_content() is None


def test_last_user_content_returns_last_user():
    s = _make([
        {"role": "user", "content": "q1"},
        {"role": "assistant", "content": "a1"},
        {"role": "user", "content": "q2"},
    ])
    assert s.last_user_content() == "q2"


def test_user_and_assistant_messages_filters():
    s = _make([
        {"role": "system", "content": "sys"},
        {"role": "user", "content": "u1"},
        {"role": "assistant", "content": "a1"},
        {"role": "user", "content": "u2"},
        {"role": "tool", "content": "t", "tool_call_id": "x"},
        {"role": "assistant", "content": "a2"},
    ])
    assert [m.content for m in s.user_messages()] == ["u1", "u2"]
    assert [m.content for m in s.assistant_messages()] == ["a1", "a2"]


def test_declared_language():
    s = _make([{"role": "user", "content": "x"}], meta={"language": "zh"})
    assert s.declared_language() == "zh"
    s2 = _make([{"role": "user", "content": "x"}], meta={})
    assert s2.declared_language() is None


def test_sample_id_prefers_meta_data_id():
    s = _make(
        [{"role": "user", "content": "x"}],
        meta={"language": "zh",
              "unique_info": {"data_id": "sha256:v1:abc123"}},
    )
    assert s.sample_id() == "sha256:v1:abc123"


def test_sample_id_fallback_to_source_and_line():
    s = _make([{"role": "user", "content": "x"}], meta={"language": "zh"})
    assert s.sample_id("shard/a.jsonl", 42) == "shard/a.jsonl:42"


def test_sample_id_raises_without_fallback_when_missing():
    s = _make([{"role": "user", "content": "x"}], meta={"language": "zh"})
    with pytest.raises(ValueError):
        s.sample_id()
```

- [ ] **Step 2: 跑测试确认失败**

```bash
pytest tests/core/test_sample.py -v
```

预期:`ModuleNotFoundError: No module named 'ruleforge.core.sample'`

- [ ] **Step 3: 写实现 `ruleforge/core/sample.py`**

```python
from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

Role = Literal["system", "user", "assistant", "tool"]


class ToolCall(BaseModel):
    model_config = ConfigDict(extra="allow")
    id: str | None = None
    type: str | None = None
    function: dict[str, Any] | None = None


class Message(BaseModel):
    model_config = ConfigDict(extra="allow")
    role: Role
    content: str | None = None
    reasoning_content: str | None = None
    weight: int | None = None
    tool_call_id: str | None = None
    tool_calls: list[ToolCall] | None = None


class MetaInfo(BaseModel):
    model_config = ConfigDict(extra="allow")
    teacher: str | None = None
    query_source: str | None = None
    language: str | None = None
    category: str | None = None
    rounds: int | None = None
    unique_info: dict[str, Any] | None = None


class Sample(BaseModel):
    model_config = ConfigDict(extra="allow")
    version: str | None = None
    meta_info: MetaInfo = Field(default_factory=MetaInfo)
    messages: list[Message]
    tools: list[dict[str, Any]] | None = None

    def user_messages(self) -> list[Message]:
        return [m for m in self.messages if m.role == "user"]

    def assistant_messages(self) -> list[Message]:
        return [m for m in self.messages if m.role == "assistant"]

    def last_assistant(self) -> Message | None:
        for m in reversed(self.messages):
            if m.role == "assistant":
                return m
        return None

    def last_assistant_content(self) -> str | None:
        m = self.last_assistant()
        return None if m is None else m.content

    def last_user_content(self) -> str | None:
        for m in reversed(self.messages):
            if m.role == "user":
                return m.content
        return None

    def declared_language(self) -> str | None:
        return self.meta_info.language

    def sample_id(self, source_path: str | None = None,
                  line_no: int | None = None) -> str:
        ui = self.meta_info.unique_info or {}
        data_id = ui.get("data_id") if isinstance(ui, dict) else None
        if data_id:
            return data_id
        if source_path is not None and line_no is not None:
            return f"{source_path}:{line_no}"
        raise ValueError(
            "sample_id unavailable: no meta_info.unique_info.data_id "
            "and no (source_path, line_no) fallback provided"
        )
```

- [ ] **Step 4: 跑测试确认通过**

```bash
pytest tests/core/test_sample.py -v
```

预期:全部 PASS。

- [ ] **Step 5: Commit**

```bash
git add ruleforge/core/sample.py tests/core/test_sample.py
git commit -m "feat(core): Sample/Message/MetaInfo models with accessors"
```

<!-- END_OF_TASK_1 -->

---

### Task 2: Verdict / Evidence / FactBag

**Files:**
- Create: `ruleforge/core/verdict.py`
- Create: `ruleforge/core/fact_bag.py`
- Test: `tests/core/test_verdict.py`
- Test: `tests/core/test_fact_bag.py`

- [ ] **Step 1: 写失败测试 `tests/core/test_verdict.py`**

```python
import pytest
from ruleforge.core.verdict import Evidence, Reject, SampleResult


def test_evidence_defaults_empty():
    e = Evidence()
    assert e.path is None and e.excerpt is None and e.extras == {}


def test_evidence_excerpt_is_truncated_to_200():
    e = Evidence(excerpt="x" * 500)
    assert len(e.excerpt) == 200


def test_reject_requires_code():
    with pytest.raises(Exception):
        Reject()
    r = Reject(code="lang.zh_user_en_assistant")
    assert r.code == "lang.zh_user_en_assistant"


def test_sample_result_passes():
    r = SampleResult(sample_id="x", verdict="pass", facts_hash="abc")
    assert r.verdict == "pass"
    assert r.reject_codes == []


def test_sample_result_rejects_with_codes():
    r = SampleResult(
        sample_id="x", verdict="reject", facts_hash="abc",
        reject_codes=["pol.a", "pol.b"],
        evidences=[Evidence(path="messages[1].content", excerpt="..."),
                   Evidence(path="messages[2].content")],
    )
    assert r.verdict == "reject"
    assert r.reject_codes == ["pol.a", "pol.b"]
    assert len(r.evidences) == 2
```

- [ ] **Step 2: 写失败测试 `tests/core/test_fact_bag.py`**

```python
import pytest
from ruleforge.core.fact_bag import FactBag


def test_fact_bag_is_readable():
    fb = FactBag({"sig.a": True, "sig.b": 42},
                 {"sig.a": "v1", "sig.b": "v1"})
    assert fb["sig.a"] is True
    assert fb["sig.b"] == 42


def test_fact_bag_is_frozen():
    fb = FactBag({"sig.a": True}, {"sig.a": "v1"})
    with pytest.raises(TypeError):
        fb["sig.a"] = False  # type: ignore[index]


def test_fact_bag_missing_key_raises():
    fb = FactBag({"sig.a": True}, {"sig.a": "v1"})
    with pytest.raises(KeyError):
        _ = fb["sig.missing"]


def test_fact_bag_get_default():
    fb = FactBag({"sig.a": True}, {"sig.a": "v1"})
    assert fb.get("sig.missing") is None
    assert fb.get("sig.missing", 99) == 99


def test_fact_bag_has():
    fb = FactBag({"sig.a": True}, {"sig.a": "v1"})
    assert fb.has("sig.a") is True
    assert fb.has("sig.x") is False


def test_fact_bag_hash_is_deterministic():
    fb1 = FactBag({"sig.a": True, "sig.b": 2}, {"sig.a": "v1", "sig.b": "v1"})
    fb2 = FactBag({"sig.b": 2, "sig.a": True}, {"sig.b": "v1", "sig.a": "v1"})
    assert fb1.content_hash() == fb2.content_hash()


def test_fact_bag_hash_sensitive_to_signal_version():
    fb1 = FactBag({"sig.a": True}, {"sig.a": "v1"})
    fb2 = FactBag({"sig.a": True}, {"sig.a": "v2"})
    assert fb1.content_hash() != fb2.content_hash()
```

- [ ] **Step 3: 跑测试确认失败**

```bash
pytest tests/core/test_verdict.py tests/core/test_fact_bag.py -v
```

预期:ModuleNotFoundError。

- [ ] **Step 4: 实现 `ruleforge/core/verdict.py`**

```python
from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, field_validator


class Evidence(BaseModel):
    model_config = ConfigDict(extra="forbid")
    path: str | None = None
    excerpt: str | None = None
    extras: dict[str, Any] = {}

    @field_validator("excerpt")
    @classmethod
    def _truncate(cls, v: str | None) -> str | None:
        if v is None:
            return None
        return v[:200]


class Reject(BaseModel):
    model_config = ConfigDict(extra="forbid")
    code: str
    evidence: Evidence | None = None


class SampleResult(BaseModel):
    model_config = ConfigDict(extra="forbid")
    sample_id: str
    verdict: Literal["pass", "reject"]
    facts_hash: str
    reject_codes: list[str] = []
    evidences: list[Evidence] = []
```

- [ ] **Step 5: 实现 `ruleforge/core/fact_bag.py`**

```python
from __future__ import annotations

import hashlib
import json
from typing import Any, Iterator, Mapping


class FactBag(Mapping[str, Any]):
    """Frozen, read-only mapping of signal_id -> value, plus per-signal versions."""

    __slots__ = ("_values", "_signal_versions")

    def __init__(self, values: Mapping[str, Any],
                 signal_versions: Mapping[str, str]) -> None:
        missing = set(values) - set(signal_versions)
        if missing:
            raise ValueError(f"signal_versions missing keys: {sorted(missing)}")
        object.__setattr__(self, "_values", dict(values))
        object.__setattr__(self, "_signal_versions", dict(signal_versions))

    def __getitem__(self, key: str) -> Any:
        return self._values[key]

    def __iter__(self) -> Iterator[str]:
        return iter(self._values)

    def __len__(self) -> int:
        return len(self._values)

    def __setitem__(self, key: str, value: Any) -> None:
        raise TypeError("FactBag is frozen")

    def has(self, key: str) -> bool:
        return key in self._values

    def signal_version(self, key: str) -> str:
        return self._signal_versions[key]

    def content_hash(self) -> str:
        payload = {
            "values": self._values,
            "versions": self._signal_versions,
        }
        blob = json.dumps(payload, sort_keys=True, ensure_ascii=False,
                          default=str).encode("utf-8")
        return hashlib.sha256(blob).hexdigest()
```

- [ ] **Step 6: 跑测试确认通过**

```bash
pytest tests/core/test_verdict.py tests/core/test_fact_bag.py -v
```

预期:全部 PASS。

- [ ] **Step 7: Commit**

```bash
git add ruleforge/core/verdict.py ruleforge/core/fact_bag.py tests/core/test_verdict.py tests/core/test_fact_bag.py
git commit -m "feat(core): Verdict/Evidence/Reject/SampleResult + FactBag"
```

<!-- END_OF_TASK_2 -->

---

### Task 3: RuleMeta 模型与 meta.yaml 加载器

**Files:**
- Create: `ruleforge/core/meta.py`
- Test: `tests/core/test_meta.py`

- [ ] **Step 1: 写失败测试 `tests/core/test_meta.py`**

```python
import textwrap
import pytest
from ruleforge.core.meta import RuleMeta, load_meta_yaml, Kind, Status


def _write(tmp_path, text):
    p = tmp_path / "meta.yaml"
    p.write_text(textwrap.dedent(text), encoding="utf-8")
    return p


def test_parses_signal_meta(tmp_path):
    p = _write(tmp_path, """
        id: sig.assistant.surrounding_ws
        kind: signal
        owner: lxs
        status: shadow
        fpr_bound: 0.0
        description: trailing/leading whitespace in assistant content
    """)
    m = load_meta_yaml(p)
    assert m.id == "sig.assistant.surrounding_ws"
    assert m.kind == "signal"
    assert m.status == "shadow"
    assert m.fpr_bound == 0.0
    assert m.depends_on == []


def test_parses_policy_meta_with_deps(tmp_path):
    p = _write(tmp_path, """
        id: pol.lang.zh_user_en_assistant
        kind: policy
        owner: lxs
        status: shadow
        fpr_bound: 0.01
        depends_on:
          - sig.lang.user_final_is_zh
          - sig.lang.assistant_final_is_en
          - sig.user.asked_english_reply
        description: user asks in zh but assistant replies in en
    """)
    m = load_meta_yaml(p)
    assert m.kind == "policy"
    assert m.fpr_bound == 0.01
    assert len(m.depends_on) == 3


def test_invalid_status_rejected(tmp_path):
    p = _write(tmp_path, """
        id: sig.x
        kind: signal
        owner: lxs
        status: unknown_status
        fpr_bound: 0.0
        description: x
    """)
    with pytest.raises(Exception):
        load_meta_yaml(p)


def test_missing_required_field_rejected(tmp_path):
    p = _write(tmp_path, """
        id: sig.x
        kind: signal
        status: shadow
        fpr_bound: 0.0
    """)
    with pytest.raises(Exception):
        load_meta_yaml(p)


def test_deprecated_requires_reason(tmp_path):
    p = _write(tmp_path, """
        id: sig.x
        kind: signal
        owner: lxs
        status: deprecated
        fpr_bound: 0.0
        description: x
    """)
    with pytest.raises(ValueError, match="deprecated_reason"):
        load_meta_yaml(p)


def test_deprecated_with_reason_ok(tmp_path):
    p = _write(tmp_path, """
        id: sig.x
        kind: signal
        owner: lxs
        status: deprecated
        deprecated_reason: superseded by sig.y
        fpr_bound: 0.0
        description: x
    """)
    m = load_meta_yaml(p)
    assert m.status == "deprecated"
    assert m.deprecated_reason == "superseded by sig.y"
```

- [ ] **Step 2: 跑测试确认失败**

```bash
pytest tests/core/test_meta.py -v
```

预期:ModuleNotFoundError。

- [ ] **Step 3: 实现 `ruleforge/core/meta.py`**

```python
from __future__ import annotations

from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, ConfigDict, model_validator

Kind = Literal["signal", "policy"]
Status = Literal["draft", "shadow", "enforce", "deprecated"]


class RuleMeta(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str
    kind: Kind
    owner: str
    status: Status
    fpr_bound: float
    description: str
    depends_on: list[str] = []
    deprecated_reason: str | None = None

    @model_validator(mode="after")
    def _require_reason_if_deprecated(self) -> "RuleMeta":
        if self.status == "deprecated" and not self.deprecated_reason:
            raise ValueError(
                "deprecated_reason is required when status=deprecated"
            )
        return self


def load_meta_yaml(path: Path | str) -> RuleMeta:
    p = Path(path)
    with p.open("r", encoding="utf-8") as fh:
        raw = yaml.safe_load(fh)
    return RuleMeta.model_validate(raw)
```

- [ ] **Step 4: 跑测试确认通过**

```bash
pytest tests/core/test_meta.py -v
```

预期:全部 PASS。

- [ ] **Step 5: Commit**

```bash
git add ruleforge/core/meta.py tests/core/test_meta.py
git commit -m "feat(core): RuleMeta pydantic model + meta.yaml loader"
```

<!-- END_OF_TASK_3 -->

---

### Task 4: Registry 与 @signal / @policy 装饰器

**Files:**
- Create: `ruleforge/core/registry.py`
- Create: `ruleforge/core/errors.py`
- Test: `tests/core/test_registry.py`

注意:本 task 实现的 `signal`/`policy` 装饰器**不**从 meta.yaml 读元数据;装饰器只接受最小必要参数(`id`、`depends_on`)。完整 RuleMeta 在 Task 6(loader)阶段从同目录 meta.yaml 加载并合并到 registry。

- [ ] **Step 1: 写失败测试 `tests/core/test_registry.py`**

```python
import pytest
from ruleforge.core.registry import (
    Registry, signal, policy, registered_signals, registered_policies,
    clear_registry,
)
from ruleforge.core.errors import RuleConflict, RuleSpecError
from ruleforge.core.fact_bag import FactBag


@pytest.fixture(autouse=True)
def _isolate():
    clear_registry()
    yield
    clear_registry()


def test_signal_decorator_registers_function():
    @signal(id="sig.test.a")
    def s(sample):
        return True

    sigs = registered_signals()
    assert "sig.test.a" in sigs
    assert sigs["sig.test.a"].fn is s


def test_signal_id_must_start_with_sig_dot():
    with pytest.raises(RuleSpecError):
        @signal(id="bad.id")
        def s(sample):
            return True


def test_policy_id_must_start_with_pol_dot():
    with pytest.raises(RuleSpecError):
        @policy(id="bad.id")
        def p(facts):
            return None


def test_duplicate_signal_id_raises():
    @signal(id="sig.test.dup")
    def s1(sample):
        return True

    with pytest.raises(RuleConflict):
        @signal(id="sig.test.dup")
        def s2(sample):
            return False


def test_policy_decorator_registers_with_deps():
    @policy(id="pol.test.x", depends_on=["sig.a", "sig.b"])
    def p(facts: FactBag):
        return None

    pols = registered_policies()
    assert "pol.test.x" in pols
    assert pols["pol.test.x"].depends_on == ["sig.a", "sig.b"]


def test_signal_records_source_hash():
    @signal(id="sig.test.h")
    def s(sample):
        return True

    sigs = registered_signals()
    h = sigs["sig.test.h"].version
    assert isinstance(h, str) and len(h) == 64  # sha256 hex


def test_clear_registry_resets():
    @signal(id="sig.test.c")
    def s(sample):
        return True

    clear_registry()
    assert registered_signals() == {}
```

- [ ] **Step 2: 跑测试确认失败**

```bash
pytest tests/core/test_registry.py -v
```

预期:ModuleNotFoundError。

- [ ] **Step 3: 实现 `ruleforge/core/errors.py`**

```python
class RuleForgeError(Exception):
    pass


class RuleSpecError(RuleForgeError):
    """Rule definition violates spec (bad id format, missing meta, etc.)."""


class RuleConflict(RuleForgeError):
    """Two rules registered with the same id."""


class FixtureViolation(RuleForgeError):
    """Fixture expectation does not match rule output."""


class DependencyError(RuleForgeError):
    """Policy depends on a signal that is missing or deprecated."""
```

- [ ] **Step 4: 实现 `ruleforge/core/registry.py`**

```python
from __future__ import annotations

import hashlib
import inspect
from dataclasses import dataclass
from typing import Any, Callable

from ruleforge.core.errors import RuleConflict, RuleSpecError
from ruleforge.core.fact_bag import FactBag
from ruleforge.core.sample import Sample
from ruleforge.core.verdict import Reject

SignalFn = Callable[[Sample], Any]
PolicyFn = Callable[[FactBag], Reject | None]


@dataclass(frozen=True)
class SignalEntry:
    id: str
    fn: SignalFn
    depends_on: tuple[str, ...]
    version: str  # sha256 of source


@dataclass(frozen=True)
class PolicyEntry:
    id: str
    fn: PolicyFn
    depends_on: tuple[str, ...]
    version: str


class _Registry:
    def __init__(self) -> None:
        self.signals: dict[str, SignalEntry] = {}
        self.policies: dict[str, PolicyEntry] = {}

    def clear(self) -> None:
        self.signals.clear()
        self.policies.clear()


_GLOBAL = _Registry()


def Registry() -> _Registry:  # accessor used by engine/loader
    return _GLOBAL


def clear_registry() -> None:
    _GLOBAL.clear()


def registered_signals() -> dict[str, SignalEntry]:
    return dict(_GLOBAL.signals)


def registered_policies() -> dict[str, PolicyEntry]:
    return dict(_GLOBAL.policies)


def _source_hash(fn: Callable[..., Any]) -> str:
    try:
        src = inspect.getsource(fn)
    except (OSError, TypeError):
        src = repr(fn)
    return hashlib.sha256(src.encode("utf-8")).hexdigest()


def signal(*, id: str, depends_on: list[str] | None = None) -> Callable[[SignalFn], SignalFn]:
    if not id.startswith("sig."):
        raise RuleSpecError(f"signal id must start with 'sig.': {id!r}")
    deps = tuple(depends_on or ())

    def deco(fn: SignalFn) -> SignalFn:
        if id in _GLOBAL.signals:
            raise RuleConflict(f"signal id already registered: {id}")
        _GLOBAL.signals[id] = SignalEntry(
            id=id, fn=fn, depends_on=deps, version=_source_hash(fn),
        )
        return fn

    return deco


def policy(*, id: str, depends_on: list[str] | None = None) -> Callable[[PolicyFn], PolicyFn]:
    if not id.startswith("pol."):
        raise RuleSpecError(f"policy id must start with 'pol.': {id!r}")
    deps = tuple(depends_on or ())

    def deco(fn: PolicyFn) -> PolicyFn:
        if id in _GLOBAL.policies:
            raise RuleConflict(f"policy id already registered: {id}")
        _GLOBAL.policies[id] = PolicyEntry(
            id=id, fn=fn, depends_on=deps, version=_source_hash(fn),
        )
        return fn

    return deco
```

- [ ] **Step 5: 跑测试确认通过**

```bash
pytest tests/core/test_registry.py -v
```

预期:全部 PASS。

- [ ] **Step 6: Commit**

```bash
git add ruleforge/core/errors.py ruleforge/core/registry.py tests/core/test_registry.py
git commit -m "feat(core): Registry + @signal/@policy decorators"
```

<!-- END_OF_TASK_4 -->

---

### Task 5: Engine 单样本执行

**Files:**
- Create: `ruleforge/core/engine.py`
- Test: `tests/core/test_engine.py`

引擎职责:接收**已注册**的 signals + policies + 元数据(此时还没有 loader,Engine 直接读 registry + 一份外部传入的 `meta_index: dict[id, RuleMeta]`),按依赖闭包懒执行 signals,遍历启用的 policies,聚合 verdict。

- [ ] **Step 1: 写失败测试 `tests/core/test_engine.py`**

```python
import pytest
from ruleforge.core.engine import Engine, RuleSet
from ruleforge.core.fact_bag import FactBag
from ruleforge.core.meta import RuleMeta
from ruleforge.core.registry import (
    signal, policy, registered_signals, registered_policies, clear_registry,
)
from ruleforge.core.sample import Sample
from ruleforge.core.verdict import Reject, Evidence
from ruleforge.core.errors import DependencyError


@pytest.fixture(autouse=True)
def _isolate():
    clear_registry()
    yield
    clear_registry()


def _meta(id: str, kind: str, status: str = "enforce", deps=None):
    return RuleMeta(
        id=id, kind=kind, owner="t", status=status, fpr_bound=0.0,
        description="t", depends_on=deps or [],
    )


def _sample(messages):
    return Sample.model_validate({
        "version": "2.0.0",
        "meta_info": {"language": "zh", "unique_info": {"data_id": "sha256:v1:zzz"}},
        "messages": messages,
    })


def test_engine_passes_when_no_policy_rejects():
    @signal(id="sig.x")
    def sx(s: Sample): return True

    @policy(id="pol.never", depends_on=["sig.x"])
    def pn(f: FactBag):
        return None

    rs = RuleSet.from_registry(meta_index={
        "sig.x": _meta("sig.x", "signal"),
        "pol.never": _meta("pol.never", "policy", deps=["sig.x"]),
    })
    eng = Engine(rs, mode="enforce_only")
    r = eng.run(_sample([{"role": "user", "content": "hi"}]))
    assert r.verdict == "pass"
    assert r.reject_codes == []


def test_engine_rejects_when_policy_returns_reject():
    @signal(id="sig.x")
    def sx(s: Sample): return True

    @policy(id="pol.r", depends_on=["sig.x"])
    def pr(f: FactBag):
        return Reject(code="r", evidence=Evidence(path="messages[0]"))

    rs = RuleSet.from_registry(meta_index={
        "sig.x": _meta("sig.x", "signal"),
        "pol.r": _meta("pol.r", "policy", deps=["sig.x"]),
    })
    r = Engine(rs).run(_sample([{"role": "user", "content": "x"}]))
    assert r.verdict == "reject"
    assert r.reject_codes == ["r"]
    assert r.evidences[0].path == "messages[0]"


def test_engine_collects_all_reject_codes():
    @signal(id="sig.x")
    def sx(s): return True

    @policy(id="pol.a", depends_on=["sig.x"])
    def pa(f): return Reject(code="a")

    @policy(id="pol.b", depends_on=["sig.x"])
    def pb(f): return Reject(code="b")

    rs = RuleSet.from_registry(meta_index={
        "sig.x": _meta("sig.x", "signal"),
        "pol.a": _meta("pol.a", "policy", deps=["sig.x"]),
        "pol.b": _meta("pol.b", "policy", deps=["sig.x"]),
    })
    r = Engine(rs).run(_sample([{"role": "user", "content": "x"}]))
    assert sorted(r.reject_codes) == ["a", "b"]


def test_engine_lazy_evaluates_signals():
    calls = {"a": 0, "b": 0}

    @signal(id="sig.a")
    def sa(s):
        calls["a"] += 1
        return True

    @signal(id="sig.b")
    def sb(s):
        calls["b"] += 1
        return True

    @policy(id="pol.uses_a", depends_on=["sig.a"])
    def pa(f): return None

    rs = RuleSet.from_registry(meta_index={
        "sig.a": _meta("sig.a", "signal"),
        "sig.b": _meta("sig.b", "signal"),
        "pol.uses_a": _meta("pol.uses_a", "policy", deps=["sig.a"]),
    })
    Engine(rs).run(_sample([{"role": "user", "content": "x"}]))
    assert calls["a"] == 1
    assert calls["b"] == 0  # sig.b not referenced by enabled policies


def test_engine_shadow_only_excluded_in_enforce_only_mode():
    @signal(id="sig.x")
    def sx(s): return True

    @policy(id="pol.shadow_only", depends_on=["sig.x"])
    def pso(f): return Reject(code="shadow")

    rs = RuleSet.from_registry(meta_index={
        "sig.x": _meta("sig.x", "signal", status="enforce"),
        "pol.shadow_only": _meta("pol.shadow_only", "policy",
                                 status="shadow", deps=["sig.x"]),
    })
    r = Engine(rs, mode="enforce_only").run(
        _sample([{"role": "user", "content": "x"}])
    )
    assert r.verdict == "pass"


def test_engine_shadow_inclusive_runs_shadow_policies():
    @signal(id="sig.x")
    def sx(s): return True

    @policy(id="pol.shadow_only", depends_on=["sig.x"])
    def pso(f): return Reject(code="shadow")

    rs = RuleSet.from_registry(meta_index={
        "sig.x": _meta("sig.x", "signal"),
        "pol.shadow_only": _meta("pol.shadow_only", "policy",
                                 status="shadow", deps=["sig.x"]),
    })
    r = Engine(rs, mode="shadow_inclusive").run(
        _sample([{"role": "user", "content": "x"}])
    )
    assert r.verdict == "reject"


def test_engine_signal_exception_isolated():
    @signal(id="sig.boom")
    def sb(s): raise RuntimeError("boom")

    @policy(id="pol.uses_boom", depends_on=["sig.boom"])
    def pb(f): return None

    rs = RuleSet.from_registry(meta_index={
        "sig.boom": _meta("sig.boom", "signal"),
        "pol.uses_boom": _meta("pol.uses_boom", "policy", deps=["sig.boom"]),
    })
    r = Engine(rs).run(_sample([{"role": "user", "content": "x"}]))
    assert r.verdict == "pass"
    assert r.errors and r.errors[0]["rule_id"] == "sig.boom"


def test_engine_missing_dependency_raises_at_construction():
    @policy(id="pol.bad", depends_on=["sig.does_not_exist"])
    def pb(f): return None

    with pytest.raises(DependencyError):
        RuleSet.from_registry(meta_index={
            "pol.bad": _meta("pol.bad", "policy", deps=["sig.does_not_exist"]),
        })


def test_engine_skips_deprecated_policies():
    @signal(id="sig.x")
    def sx(s): return True

    @policy(id="pol.dep", depends_on=["sig.x"])
    def pd(f): return Reject(code="dep")

    meta_dep = RuleMeta(id="pol.dep", kind="policy", owner="t",
                        status="deprecated", fpr_bound=0.0,
                        description="t", depends_on=["sig.x"],
                        deprecated_reason="superseded")
    rs = RuleSet.from_registry(meta_index={
        "sig.x": _meta("sig.x", "signal"),
        "pol.dep": meta_dep,
    })
    r = Engine(rs).run(_sample([{"role": "user", "content": "x"}]))
    assert r.verdict == "pass"
```

- [ ] **Step 2: 跑测试确认失败**

```bash
pytest tests/core/test_engine.py -v
```

预期:ModuleNotFoundError。

- [ ] **Step 3: 实现 `ruleforge/core/engine.py`**

```python
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal

from ruleforge.core.errors import DependencyError
from ruleforge.core.fact_bag import FactBag
from ruleforge.core.meta import RuleMeta, Status
from ruleforge.core.registry import (
    PolicyEntry, Registry, SignalEntry, registered_policies, registered_signals,
)
from ruleforge.core.sample import Sample
from ruleforge.core.verdict import Evidence, Reject, SampleResult

Mode = Literal["enforce_only", "shadow_inclusive"]
_ACTIVE_FOR_ENFORCE: set[Status] = {"enforce"}
_ACTIVE_FOR_SHADOW: set[Status] = {"shadow", "enforce"}


@dataclass(frozen=True)
class _BoundSignal:
    entry: SignalEntry
    meta: RuleMeta


@dataclass(frozen=True)
class _BoundPolicy:
    entry: PolicyEntry
    meta: RuleMeta


@dataclass
class RuleSet:
    signals: dict[str, _BoundSignal]
    policies: dict[str, _BoundPolicy]

    @classmethod
    def from_registry(cls, meta_index: dict[str, RuleMeta],
                      policy_whitelist: set[str] | None = None) -> "RuleSet":
        signals: dict[str, _BoundSignal] = {}
        policies: dict[str, _BoundPolicy] = {}
        sig_entries = registered_signals()
        pol_entries = registered_policies()
        for sid, entry in sig_entries.items():
            meta = meta_index.get(sid)
            if meta is None:
                # registration without meta means caller forgot to load it;
                # for engine-level tests we tolerate by synthesizing default meta
                meta = RuleMeta(id=sid, kind="signal", owner="?",
                                status="enforce", fpr_bound=0.0,
                                description="(no meta)", depends_on=list(entry.depends_on))
            signals[sid] = _BoundSignal(entry=entry, meta=meta)
        for pid, entry in pol_entries.items():
            if policy_whitelist is not None and pid not in policy_whitelist:
                continue
            meta = meta_index.get(pid)
            if meta is None:
                meta = RuleMeta(id=pid, kind="policy", owner="?",
                                status="enforce", fpr_bound=0.0,
                                description="(no meta)", depends_on=list(entry.depends_on))
            policies[pid] = _BoundPolicy(entry=entry, meta=meta)

        # validate dependency closure
        for pid, bp in policies.items():
            for dep in bp.entry.depends_on:
                if dep not in signals:
                    raise DependencyError(
                        f"policy {pid!r} depends on missing signal {dep!r}"
                    )
                if signals[dep].meta.status == "deprecated":
                    raise DependencyError(
                        f"policy {pid!r} depends on deprecated signal {dep!r}"
                    )
        return cls(signals=signals, policies=policies)


class Engine:
    def __init__(self, ruleset: RuleSet, mode: Mode = "enforce_only") -> None:
        self.ruleset = ruleset
        self.mode = mode
        self._active_statuses = (_ACTIVE_FOR_SHADOW if mode == "shadow_inclusive"
                                 else _ACTIVE_FOR_ENFORCE)
        # active policies = those whose status is active AND deps are usable
        self._active_policies = [
            bp for bp in ruleset.policies.values()
            if bp.meta.status in self._active_statuses
        ]
        # signal closure = signals reached by active policies' deps
        needed: set[str] = set()
        for bp in self._active_policies:
            needed.update(bp.entry.depends_on)
        # always include signals in shadow when shadow_inclusive (for fact_store fidelity)
        if mode == "shadow_inclusive":
            needed.update(
                sid for sid, bs in ruleset.signals.items()
                if bs.meta.status in _ACTIVE_FOR_SHADOW
            )
        self._signal_closure = needed

    def run(self, sample: Sample, *,
            source_path: str | None = None,
            line_no: int | None = None) -> SampleResult:
        sid = sample.sample_id(source_path, line_no)
        values: dict[str, Any] = {}
        versions: dict[str, str] = {}
        errors: list[dict[str, Any]] = []
        for sig_id in self._signal_closure:
            bs = self.ruleset.signals[sig_id]
            try:
                values[sig_id] = bs.entry.fn(sample)
                versions[sig_id] = bs.entry.version
            except Exception as e:  # signal isolation
                errors.append({"rule_id": sig_id, "stage": "signal",
                               "error": repr(e)})
        facts = FactBag(values, versions)

        reject_codes: list[str] = []
        evidences: list[Evidence] = []
        for bp in self._active_policies:
            # if any dep failed, skip this policy
            if any(dep not in values for dep in bp.entry.depends_on):
                continue
            try:
                out = bp.entry.fn(facts)
            except Exception as e:
                errors.append({"rule_id": bp.entry.id, "stage": "policy",
                               "error": repr(e)})
                continue
            if out is None:
                continue
            if not isinstance(out, Reject):
                errors.append({"rule_id": bp.entry.id, "stage": "policy",
                               "error": f"non-Reject return: {type(out)}"})
                continue
            reject_codes.append(out.code)
            if out.evidence is not None:
                evidences.append(out.evidence)

        verdict = "reject" if reject_codes else "pass"
        self._last_facts = facts
        return SampleResult(
            sample_id=sid, verdict=verdict, facts_hash=facts.content_hash(),
            reject_codes=reject_codes, evidences=evidences,
            errors=errors,
        )

    def last_facts(self) -> FactBag:
        if self._last_facts is None:
            raise RuntimeError("Engine.run() has not been called yet")
        return self._last_facts
```

`Engine.__init__` 需要初始化 `self._last_facts: FactBag | None = None`。把这一行加进构造函数顶部。

- [ ] **Step 4: 给 SampleResult 加 `errors` 字段**

回 `ruleforge/core/verdict.py`,在 `SampleResult` 上加:

```python
class SampleResult(BaseModel):
    model_config = ConfigDict(extra="forbid")
    sample_id: str
    verdict: Literal["pass", "reject"]
    facts_hash: str
    reject_codes: list[str] = []
    evidences: list[Evidence] = []
    errors: list[dict] = []
```

并在 `tests/core/test_verdict.py` 的 `test_sample_result_passes` 后追加:

```python
def test_sample_result_default_errors_empty():
    r = SampleResult(sample_id="x", verdict="pass", facts_hash="abc")
    assert r.errors == []
```

并给 `tests/core/test_engine.py` 加一条 `last_facts()` 测试:

```python
def test_engine_last_facts_returns_most_recent():
    @signal(id="sig.x")
    def sx(s): return True

    @policy(id="pol.p", depends_on=["sig.x"])
    def pp(f): return None

    rs = RuleSet.from_registry(meta_index={
        "sig.x": _meta("sig.x", "signal"),
        "pol.p": _meta("pol.p", "policy", deps=["sig.x"]),
    })
    eng = Engine(rs)
    eng.run(_sample([{"role": "user", "content": "x"}]))
    assert eng.last_facts()["sig.x"] is True


def test_engine_last_facts_before_run_raises():
    rs = RuleSet.from_registry(meta_index={})
    eng = Engine(rs)
    with pytest.raises(RuntimeError):
        eng.last_facts()
```

- [ ] **Step 5: 跑全部 core 测试确认通过**

```bash
pytest tests/core/ -v
```

预期:Task 1–5 全部 PASS。

- [ ] **Step 6: Commit**

```bash
git add ruleforge/core/engine.py ruleforge/core/verdict.py tests/core/test_engine.py tests/core/test_verdict.py
git commit -m "feat(core): Engine + RuleSet (lazy DAG, shadow/enforce modes, error isolation)"
```

<!-- END_OF_TASK_5 -->

---

### Task 6: Rule 文件夹布局与 loader

**Files:**
- Create: `ruleforge/core/loader.py`
- Test: `tests/core/test_loader.py`
- Create: `tests/core/fixtures/sample_rules_tree/` (测试用的临时规则树模板)

Loader 职责:
1. 递归 import `ruleforge.rules.signals.*` 和 `ruleforge.rules.policies.*`(触发 `@signal` / `@policy` 注册)。
2. 对每个规则目录加载同目录下的 `meta.yaml`,构建 `meta_index: dict[id, RuleMeta]`。
3. 校验 registry 的 id 与 meta_index 一一对应(装饰器注册了但没有 meta.yaml,或反之,都报错)。
4. 返回 `(signals_dict, policies_dict, meta_index)` 三元组给 Engine 用。

- [ ] **Step 1: 写失败测试 `tests/core/test_loader.py`**

```python
import textwrap
from pathlib import Path
import pytest

from ruleforge.core.loader import load_rules_from_dir
from ruleforge.core.registry import clear_registry
from ruleforge.core.errors import RuleSpecError


@pytest.fixture(autouse=True)
def _isolate():
    clear_registry()
    yield
    clear_registry()


def _make_rule(root: Path, kind: str, slug: str, rule_id: str,
               body: str, deps=None, status="shadow"):
    d = root / kind / slug
    d.mkdir(parents=True)
    (d / "__init__.py").write_text("")
    (d / "rule.py").write_text(textwrap.dedent(body))
    depends_lines = "\ndepends_on:\n" + "".join(f"  - {x}\n" for x in (deps or [])) if deps else ""
    (d / "meta.yaml").write_text(textwrap.dedent(f"""
        id: {rule_id}
        kind: {'signal' if kind == 'signals' else 'policy'}
        owner: lxs
        status: {status}
        fpr_bound: 0.0
        description: test rule
    """) + depends_lines)


def test_loads_signal_and_policy_tree(tmp_path):
    pkg_root = tmp_path / "rules_pkg"
    pkg_root.mkdir()
    (pkg_root / "__init__.py").write_text("")
    (pkg_root / "signals").mkdir()
    (pkg_root / "signals" / "__init__.py").write_text("")
    (pkg_root / "policies").mkdir()
    (pkg_root / "policies" / "__init__.py").write_text("")

    _make_rule(pkg_root, "signals", "s_a", "sig.t.a", """
        from ruleforge.core.registry import signal

        @signal(id="sig.t.a")
        def s(sample):
            return True
    """)

    _make_rule(pkg_root, "policies", "p_x", "pol.t.x", """
        from ruleforge.core.registry import policy

        @policy(id="pol.t.x", depends_on=["sig.t.a"])
        def p(facts):
            return None
    """, deps=["sig.t.a"])

    signals, policies, meta_index = load_rules_from_dir(pkg_root)
    assert "sig.t.a" in signals
    assert "pol.t.x" in policies
    assert meta_index["sig.t.a"].kind == "signal"
    assert meta_index["pol.t.x"].depends_on == ["sig.t.a"]


def test_loader_errors_when_meta_id_mismatches_decorator(tmp_path):
    pkg_root = tmp_path / "rules_pkg"
    pkg_root.mkdir()
    (pkg_root / "__init__.py").write_text("")
    (pkg_root / "signals").mkdir()
    (pkg_root / "signals" / "__init__.py").write_text("")

    _make_rule(pkg_root, "signals", "s_a", "sig.wrong_id", """
        from ruleforge.core.registry import signal

        @signal(id="sig.right_id")
        def s(sample):
            return True
    """)

    with pytest.raises(RuleSpecError, match="id mismatch"):
        load_rules_from_dir(pkg_root)


def test_loader_errors_on_rule_without_meta_yaml(tmp_path):
    pkg_root = tmp_path / "rules_pkg"
    pkg_root.mkdir()
    (pkg_root / "__init__.py").write_text("")
    (pkg_root / "signals").mkdir()
    (pkg_root / "signals" / "__init__.py").write_text("")
    d = pkg_root / "signals" / "lone"
    d.mkdir()
    (d / "__init__.py").write_text("")
    (d / "rule.py").write_text(textwrap.dedent("""
        from ruleforge.core.registry import signal

        @signal(id="sig.lone")
        def s(sample):
            return True
    """))
    # no meta.yaml

    with pytest.raises(RuleSpecError, match="missing meta.yaml"):
        load_rules_from_dir(pkg_root)


def test_loader_errors_on_meta_yaml_without_rule_py(tmp_path):
    pkg_root = tmp_path / "rules_pkg"
    pkg_root.mkdir()
    (pkg_root / "__init__.py").write_text("")
    (pkg_root / "signals").mkdir()
    (pkg_root / "signals" / "__init__.py").write_text("")
    d = pkg_root / "signals" / "ghost"
    d.mkdir()
    (d / "__init__.py").write_text("")
    (d / "meta.yaml").write_text(textwrap.dedent("""
        id: sig.ghost
        kind: signal
        owner: lxs
        status: shadow
        fpr_bound: 0.0
        description: orphan
    """))
    # no rule.py

    with pytest.raises(RuleSpecError, match="meta.yaml without rule.py"):
        load_rules_from_dir(pkg_root)
```

- [ ] **Step 2: 跑测试确认失败**

```bash
pytest tests/core/test_loader.py -v
```

预期:ModuleNotFoundError。

- [ ] **Step 3: 实现 `ruleforge/core/loader.py`**

```python
from __future__ import annotations

import importlib.util
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from ruleforge.core.errors import RuleSpecError
from ruleforge.core.meta import RuleMeta, load_meta_yaml
from ruleforge.core.registry import (
    PolicyEntry, SignalEntry, clear_registry,
    registered_policies, registered_signals,
)


@dataclass(frozen=True)
class LoadedRules:
    signals: dict[str, SignalEntry]
    policies: dict[str, PolicyEntry]
    meta_index: dict[str, RuleMeta]


def _import_rule_file(rule_py: Path) -> None:
    # Unique module name so the same rule loaded twice gets fresh bindings.
    mod_name = f"_rf_rules_{rule_py.parent.name}_{abs(hash(str(rule_py)))}"
    spec = importlib.util.spec_from_file_location(mod_name, rule_py)
    if spec is None or spec.loader is None:
        raise RuleSpecError(f"cannot load rule module: {rule_py}")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[mod_name] = mod
    spec.loader.exec_module(mod)


def load_rules_from_dir(root: Path | str) -> LoadedRules:
    root = Path(root)
    clear_registry()

    meta_index: dict[str, RuleMeta] = {}
    seen_ids_in_files: dict[str, Path] = {}

    for kind_dir_name in ("signals", "policies"):
        kind_dir = root / kind_dir_name
        if not kind_dir.is_dir():
            continue
        for rule_dir in sorted(p for p in kind_dir.iterdir() if p.is_dir()):
            rule_py = rule_dir / "rule.py"
            meta_yaml = rule_dir / "meta.yaml"
            if rule_py.exists() and not meta_yaml.exists():
                raise RuleSpecError(
                    f"{rule_dir}: missing meta.yaml beside rule.py"
                )
            if meta_yaml.exists() and not rule_py.exists():
                raise RuleSpecError(
                    f"{rule_dir}: meta.yaml without rule.py"
                )
            if not rule_py.exists():
                continue
            meta = load_meta_yaml(meta_yaml)
            meta_index[meta.id] = meta
            seen_ids_in_files[meta.id] = rule_dir
            _import_rule_file(rule_py)

    sigs = registered_signals()
    pols = registered_policies()

    registered_ids = set(sigs) | set(pols)
    meta_ids = set(meta_index)

    only_in_code = registered_ids - meta_ids
    only_in_meta = meta_ids - registered_ids
    if only_in_code:
        raise RuleSpecError(
            f"registered rules without matching meta.yaml: {sorted(only_in_code)}"
        )
    if only_in_meta:
        raise RuleSpecError(
            f"meta.yaml entries without @signal/@policy registration: "
            f"{sorted(only_in_meta)}"
        )

    # kind consistency: meta.kind must match which registry the id landed in
    for rid, meta in meta_index.items():
        if meta.kind == "signal" and rid not in sigs:
            raise RuleSpecError(f"{rid}: meta says signal but not registered as one")
        if meta.kind == "policy" and rid not in pols:
            raise RuleSpecError(f"{rid}: meta says policy but not registered as one")

    # Decorator id must equal meta.yaml id (guard against copy-paste drift)
    for rid, rule_dir in seen_ids_in_files.items():
        if rid not in registered_ids:
            raise RuleSpecError(
                f"{rule_dir}: id mismatch between meta.yaml ({rid}) and @signal/@policy"
            )

    return LoadedRules(signals=sigs, policies=pols, meta_index=meta_index)
```

- [ ] **Step 4: 跑测试确认通过**

```bash
pytest tests/core/test_loader.py -v
```

预期:全部 PASS。

- [ ] **Step 5: Commit**

```bash
git add ruleforge/core/loader.py tests/core/test_loader.py
git commit -m "feat(core): rule loader (recursive import + meta.yaml index + consistency checks)"
```

<!-- END_OF_TASK_6 -->

---

### Task 7: 通用 fixture 加载器(CI 精度合约)

**Files:**
- Create: `tests/rules/conftest.py`
- Create: `tests/rules/test_all_fixtures.py`
- Create: `ruleforge/core/contract.py`

职责:
1. 遍历 `ruleforge/rules/{signals,policies}/*/fixtures/{pos,neg}/*.json`。
2. 每条 fixture 是完整 Sample JSON。
3. 约定:对于 **signal**,pos 意味着 signal 返回 truthy(对 bool 即 True;对 list 即非空;其它 = 非 None 且非默认值);neg 即 falsy。对于 **policy**,pos 意味着该 policy 返回 Reject,neg 意味着该 policy 返回 None。
4. 下界:signal ≥ `RULEFORGE_MIN_POS_FIXTURES`(默认 3)正 + neg 等量;policy 同。
5. 每条 fixture 生成一个 pytest 参数化 case;命名为 `rule_id::pos/001`。

注意:Task 7 建立的是**测试框架**,本时刻 rules/ 目录还是空的,所以测试用 `--ignore-missing-rules` 模式或参数化空集合来验证框架本身可跑。真正的 fixture 会在 Task 8-22 每条规则一起出现。

- [ ] **Step 1: 实现 `ruleforge/core/contract.py`**

```python
from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable

from ruleforge.core.loader import LoadedRules
from ruleforge.core.meta import RuleMeta
from ruleforge.core.sample import Sample


@dataclass(frozen=True)
class FixtureCase:
    rule_id: str
    kind: str         # "signal" | "policy"
    label: str        # "pos" | "neg"
    path: Path
    sample: Sample


def min_pos_fixtures(kind: str) -> int:
    env = f"RULEFORGE_MIN_POS_FIXTURES_{kind.upper()}"
    return int(os.environ.get(env, os.environ.get("RULEFORGE_MIN_POS_FIXTURES", "3")))


def min_neg_fixtures(kind: str) -> int:
    env = f"RULEFORGE_MIN_NEG_FIXTURES_{kind.upper()}"
    return int(os.environ.get(env, os.environ.get("RULEFORGE_MIN_NEG_FIXTURES", "3")))


def discover_fixtures(rules_root: Path) -> list[FixtureCase]:
    cases: list[FixtureCase] = []
    for kind_name in ("signals", "policies"):
        kind_dir = rules_root / kind_name
        if not kind_dir.is_dir():
            continue
        kind = "signal" if kind_name == "signals" else "policy"
        for rule_dir in sorted(p for p in kind_dir.iterdir() if p.is_dir()):
            fx_dir = rule_dir / "fixtures"
            if not fx_dir.is_dir():
                continue
            # rule_id is derived from meta.yaml
            from ruleforge.core.meta import load_meta_yaml
            meta_yaml = rule_dir / "meta.yaml"
            if not meta_yaml.exists():
                continue
            meta = load_meta_yaml(meta_yaml)
            for label in ("pos", "neg"):
                label_dir = fx_dir / label
                if not label_dir.is_dir():
                    continue
                for jf in sorted(label_dir.glob("*.json")):
                    data = json.loads(jf.read_text(encoding="utf-8"))
                    sample = Sample.model_validate(data)
                    cases.append(FixtureCase(
                        rule_id=meta.id, kind=kind, label=label,
                        path=jf, sample=sample,
                    ))
    return cases


def count_by_rule(cases: Iterable[FixtureCase]) -> dict[tuple[str, str], int]:
    out: dict[tuple[str, str], int] = {}
    for c in cases:
        out[(c.rule_id, c.label)] = out.get((c.rule_id, c.label), 0) + 1
    return out
```

- [ ] **Step 2: 实现 `tests/rules/conftest.py`**

```python
from __future__ import annotations

from pathlib import Path

import pytest

from ruleforge.core.contract import discover_fixtures
from ruleforge.core.loader import load_rules_from_dir


RULES_ROOT = Path(__file__).resolve().parents[2] / "ruleforge" / "rules"


@pytest.fixture(scope="session")
def loaded_rules():
    return load_rules_from_dir(RULES_ROOT)


def pytest_generate_tests(metafunc):
    if "fixture_case" in metafunc.fixturenames:
        cases = discover_fixtures(RULES_ROOT)
        ids = [f"{c.rule_id}::{c.label}/{c.path.stem}" for c in cases]
        metafunc.parametrize("fixture_case", cases, ids=ids)
```

- [ ] **Step 3: 实现 `tests/rules/test_all_fixtures.py`**

```python
from __future__ import annotations

import pytest

from ruleforge.core.contract import (
    count_by_rule, discover_fixtures, min_neg_fixtures, min_pos_fixtures,
)
from ruleforge.core.engine import Engine, RuleSet
from ruleforge.core.fact_bag import FactBag
from tests.rules.conftest import RULES_ROOT


def _signal_truthy(v):
    if v is None:
        return False
    if isinstance(v, (bool, int, float, str, list, tuple, dict, set)):
        return bool(v)
    return True


def test_fixture_counts_meet_minimum(loaded_rules):
    cases = discover_fixtures(RULES_ROOT)
    counts = count_by_rule(cases)
    shortfalls = []
    # Only check rules that actually have at least one fixture file —
    # rules that ship without any fixtures fail via a separate check below.
    rule_kinds = {
        **{rid: "signal" for rid in loaded_rules.signals},
        **{rid: "policy" for rid in loaded_rules.policies},
    }
    for rid, kind in rule_kinds.items():
        pos = counts.get((rid, "pos"), 0)
        neg = counts.get((rid, "neg"), 0)
        mpos = min_pos_fixtures(kind)
        mneg = min_neg_fixtures(kind)
        if pos < mpos or neg < mneg:
            shortfalls.append(
                f"{rid} ({kind}): pos={pos}/{mpos}, neg={neg}/{mneg}"
            )
    assert not shortfalls, "fixture shortfall:\n" + "\n".join(shortfalls)


def test_fixture_case(loaded_rules, fixture_case):
    c = fixture_case

    if c.kind == "signal":
        entry = loaded_rules.signals[c.rule_id]
        value = entry.fn(c.sample)
        if c.label == "pos":
            assert _signal_truthy(value), (
                f"{c.path} expected truthy signal value, got {value!r}"
            )
        else:
            assert not _signal_truthy(value), (
                f"{c.path} expected falsy signal value, got {value!r}"
            )
    else:
        # Policy: build a RuleSet scoped to the policy and its deps,
        # run engine in shadow_inclusive mode so policy status doesn't gate us.
        rs = RuleSet.from_registry(
            meta_index=loaded_rules.meta_index,
            policy_whitelist={c.rule_id},
        )
        result = Engine(rs, mode="shadow_inclusive").run(c.sample)
        if c.label == "pos":
            assert c.rule_id in result.reject_codes, (
                f"{c.path} expected policy {c.rule_id} to reject, "
                f"got codes={result.reject_codes}"
            )
        else:
            assert c.rule_id not in result.reject_codes, (
                f"{c.path} expected policy {c.rule_id} NOT to reject, "
                f"got codes={result.reject_codes}"
            )
```

**注意**:`RuleSet.from_registry` 的 `policy_whitelist` kwarg 已在 Task 5 定义。

- [ ] **Step 4: 加一条测试 `policy_whitelist` 在 Task 5 的单测文件里**

在 `tests/core/test_engine.py` 末尾追加:

```python
def test_ruleset_policy_whitelist_filters():
    @signal(id="sig.x")
    def sx(s): return True

    @policy(id="pol.a", depends_on=["sig.x"])
    def pa(f): return Reject(code="a")

    @policy(id="pol.b", depends_on=["sig.x"])
    def pb(f): return Reject(code="b")

    rs = RuleSet.from_registry(
        meta_index={
            "sig.x": _meta("sig.x", "signal"),
            "pol.a": _meta("pol.a", "policy", deps=["sig.x"]),
            "pol.b": _meta("pol.b", "policy", deps=["sig.x"]),
        },
        policy_whitelist={"pol.a"},
    )
    r = Engine(rs, mode="shadow_inclusive").run(_sample([{"role": "user", "content": "x"}]))
    assert r.reject_codes == ["a"]
```

跑 `pytest tests/core/test_engine.py -v` 确认通过。

- [ ] **Step 5: 跑(此时 rules/ 为空,框架应成功但参数化为空)**

```bash
pytest tests/rules/ -v
```

预期:`test_fixture_counts_meet_minimum` PASS(rules 空集 → 无 shortfall);`test_fixture_case` 参数化为 0 → collected but not run(or `0 tests ran`)。`tests/core/` 全 PASS。

- [ ] **Step 6: Commit**

```bash
git add ruleforge/core/contract.py ruleforge/core/engine.py tests/rules/ tests/core/test_engine.py
git commit -m "feat(core): generic fixture loader + RuleSet policy_whitelist"
```

<!-- END_OF_TASK_7 -->

---

## 规则 Task 模板(后续 rule tasks 统一遵循)

从 Task 8 起,每条规则一个 task,遵循同一结构。为避免重复描述,此处一次定义;每个 rule task 只给出**差异**(rule.py / meta.yaml / fixture 样本与 reason)。

每个 rule task 的标准步骤:

1. **Step 1: 创建规则目录结构**
   ```
   mkdir -p ruleforge/rules/<signals|policies>/<slug>/fixtures/{pos,neg}
   touch ruleforge/rules/<signals|policies>/<slug>/__init__.py
   ```
2. **Step 2: 写 `rule.py`**(完整实现,本 task 提供)
3. **Step 3: 写 `meta.yaml`**(本 task 提供)
4. **Step 4: 写 3 个 pos fixtures 与 3 个 neg fixtures**(`001.json`/`002.json`/`003.json` 各 pos/neg,每条附 `00N.reason.md`)
5. **Step 5: 跑 fixture 测试**
   ```bash
   pytest tests/rules/ -v -k "<rule_id_slug>"
   ```
   预期:所有 6 条 fixture case 以及 `test_fixture_counts_meet_minimum` 全 PASS。
6. **Step 6: Commit**
   ```bash
   git add ruleforge/rules/<signals|policies>/<slug>/
   git commit -m "feat(rules): <rule_id>"
   ```

所有 Sample fixture 的最简骨架(本 plan 中以紧凑形式给出,工程师需保留 JSON 有效性):

```json
{
  "version": "2.0.0",
  "meta_info": {"language": "zh", "category": "code",
                 "unique_info": {"data_id": "sha256:v1:<任意唯一值>"}},
  "messages": [
    {"role": "user", "content": "..."},
    {"role": "assistant", "content": "..."}
  ]
}
```

reason.md 格式:一句话说明"为什么这是 pos/neg",不超过 3 行。

---

### Task 8: sig.assistant.surrounding_ws

**Files:**
- Create: `ruleforge/rules/signals/assistant_surrounding_ws/__init__.py` (empty)
- Create: `ruleforge/rules/signals/assistant_surrounding_ws/rule.py`
- Create: `ruleforge/rules/signals/assistant_surrounding_ws/meta.yaml`
- Create: `ruleforge/rules/signals/assistant_surrounding_ws/fixtures/{pos,neg}/00{1,2,3}.json` (+ `.reason.md`)

**`rule.py`:**

```python
from ruleforge.core.registry import signal
from ruleforge.core.sample import Sample


@signal(id="sig.assistant.surrounding_ws")
def has_surrounding_ws(sample: Sample) -> bool:
    content = sample.last_assistant_content()
    if content is None or content == "":
        return False
    return content != content.strip()
```

**`meta.yaml`:**

```yaml
id: sig.assistant.surrounding_ws
kind: signal
owner: lxs
status: shadow
fpr_bound: 0.0
description: last assistant content has leading or trailing whitespace
```

**Fixtures — `fixtures/pos/001.json`** (trailing newline):

```json
{"version":"2.0.0","meta_info":{"language":"en","unique_info":{"data_id":"sha256:v1:pos1"}},"messages":[{"role":"user","content":"hi"},{"role":"assistant","content":"Hello there.\n"}]}
```

`001.reason.md`: `assistant content 末尾有 \n,应触发。`

**`fixtures/pos/002.json`** (leading space):

```json
{"version":"2.0.0","meta_info":{"language":"en","unique_info":{"data_id":"sha256:v1:pos2"}},"messages":[{"role":"user","content":"q"},{"role":"assistant","content":"   answer"}]}
```

`002.reason.md`: `assistant content 开头有空格,应触发。`

**`fixtures/pos/003.json`** (both ends):

```json
{"version":"2.0.0","meta_info":{"language":"en","unique_info":{"data_id":"sha256:v1:pos3"}},"messages":[{"role":"user","content":"q"},{"role":"assistant","content":"\tanswer\t"}]}
```

`003.reason.md`: `前后都有空白,应触发。`

**`fixtures/neg/001.json`** (clean):

```json
{"version":"2.0.0","meta_info":{"language":"en","unique_info":{"data_id":"sha256:v1:neg1"}},"messages":[{"role":"user","content":"hi"},{"role":"assistant","content":"Hello."}]}
```

`001.reason.md`: `assistant content 完全干净,不应触发。`

**`fixtures/neg/002.json`** (internal whitespace only):

```json
{"version":"2.0.0","meta_info":{"language":"en","unique_info":{"data_id":"sha256:v1:neg2"}},"messages":[{"role":"user","content":"q"},{"role":"assistant","content":"line one\nline two"}]}
```

`002.reason.md`: `中间有换行但首尾干净,不应触发。`

**`fixtures/neg/003.json`** (empty content — 不应触发,空值走另一条规则):

```json
{"version":"2.0.0","meta_info":{"language":"en","unique_info":{"data_id":"sha256:v1:neg3"}},"messages":[{"role":"user","content":"q"},{"role":"assistant","content":""}]}
```

`003.reason.md`: `空字符串不算首尾空白,留给 content_empty 规则判定。`

执行标准 Step 5/6。

<!-- END_OF_TASK_8 -->

---

### Task 9: sig.assistant.content_empty

**`rule.py`:**

```python
from ruleforge.core.registry import signal
from ruleforge.core.sample import Sample


@signal(id="sig.assistant.content_empty")
def content_empty(sample: Sample) -> bool:
    content = sample.last_assistant_content()
    if content is None:
        return True
    return content.strip() == ""
```

**`meta.yaml`:**

```yaml
id: sig.assistant.content_empty
kind: signal
owner: lxs
status: shadow
fpr_bound: 0.0
description: last assistant content is None or blank after strip
```

**Fixtures** (path 省略,都在 `ruleforge/rules/signals/assistant_content_empty/fixtures/...`):

pos/001.json (empty string): content `""` — reason: `空串,应触发`
pos/002.json (only whitespace): content `"   \n\t  "` — reason: `全空白,应触发`
pos/003.json (content null): assistant message `{"role":"assistant","content":null}` — reason: `content=null,应触发`
neg/001.json (non-empty): content `"ok"` — reason: `有内容,不应触发`
neg/002.json (single char): content `"a"` — reason: `单字符也算有效`
neg/003.json (no assistant message at all): only `user` message — reason: `没有 assistant 消息,last_assistant_content 返回 None 触发;但语义上这该归结构规则`。

**重要**:`neg/003.json` 与 implementation 冲突——`last_assistant_content()` 在无 assistant 时返回 None,implementation 会判 True(empty)。这**应该是**一个"pos"。修正:删除此 neg 思路,改为:

neg/003.json: 多轮对话,最后一条 assistant 非空 — `messages: [user "q1", assistant "short", user "q2", assistant "done"]`。content = `"done"`,不应触发。

完整 fixtures/neg/003.json:

```json
{"version":"2.0.0","meta_info":{"language":"en","unique_info":{"data_id":"sha256:v1:ce_neg3"}},"messages":[{"role":"user","content":"q1"},{"role":"assistant","content":"short"},{"role":"user","content":"q2"},{"role":"assistant","content":"done"}]}
```

reason: `多轮且末条 assistant 有内容,不应触发`。

执行标准 Step 5/6。commit message: `feat(rules): sig.assistant.content_empty`

<!-- END_OF_TASK_9 -->

---

### Task 10: sig.structure.last_role_is_assistant

> **Plan 增补**:spec §9.1 的 10 条 signal 没有此条,但 `pol.structure.assistant_missing` 必须依赖一个判定 "最后一条消息是否 assistant" 的事实,否则会违反"signal 是事实、policy 只读 facts"的架构。引入此 signal,值为 bool。

**`rule.py`:**

```python
from ruleforge.core.registry import signal
from ruleforge.core.sample import Sample


@signal(id="sig.structure.last_role_is_assistant")
def last_is_assistant(sample: Sample) -> bool:
    if not sample.messages:
        return False
    return sample.messages[-1].role == "assistant"
```

**`meta.yaml`:**

```yaml
id: sig.structure.last_role_is_assistant
kind: signal
owner: lxs
status: shadow
fpr_bound: 0.0
description: the final message in the conversation is an assistant turn
```

**Fixtures:**

Note: 此 signal 的"正例"(True)=结构正常,"负例"(False)=结构破损。但在 pos/neg 的 fixture 命名里,我们遵循**触发 / 不触发**而非**好/坏**。因此:
- pos/ = signal 返回 True(最后是 assistant),非破损样本。
- neg/ = signal 返回 False。

下游 policy `pol.structure.assistant_missing` 会对 `not sig.structure.last_role_is_assistant` 为真时 reject。

pos/001–003.json:三种正常对话,末条 assistant。示例 001:

```json
{"version":"2.0.0","meta_info":{"language":"en","unique_info":{"data_id":"sha256:v1:slra_pos1"}},"messages":[{"role":"user","content":"q"},{"role":"assistant","content":"a"}]}
```

pos/002: 多轮正常;pos/003: 含 system + user + assistant。

neg/001: 末条 user — `[{user},{assistant},{user}]`。
neg/002: 末条 tool — `[{user},{assistant tool_calls},{tool}]`。
neg/003: 空 messages `[]`(合法吗?Pydantic 允许空 list;此处测试 signal 对空 list 返回 False)。

执行标准 Step 5/6。

<!-- END_OF_TASK_10 -->

---

### Task 11: sig.lang.declared

**`rule.py`:**

```python
from ruleforge.core.registry import signal
from ruleforge.core.sample import Sample


@signal(id="sig.lang.declared")
def declared_language(sample: Sample) -> str | None:
    return sample.declared_language()
```

**`meta.yaml`:**

```yaml
id: sig.lang.declared
kind: signal
owner: lxs
status: shadow
fpr_bound: 0.0
description: meta_info.language as declared by upstream pipeline
```

**Fixture 语义说明**:返回 str|None。通用加载器对 truthy=pos。"str 非空"是 truthy,None 是 falsy。
- pos:`meta_info.language` 有值("en" / "zh" / "ja")。
- neg:`meta_info.language` 缺失或显式 null。

pos/001 language="en";pos/002 language="zh";pos/003 language="ja"。
neg/001 meta_info 无 language 字段;neg/002 language=null(显式 null);neg/003 meta_info 整体缺失(`"meta_info": {}`)。

所有 messages 都用最简 user+assistant。

执行标准 Step 5/6。

<!-- END_OF_TASK_11 -->

---

### Task 12: 共享语言识别工具 + sig.lang.user_final_is_zh

> **Plan 注**:语言识别的 strip-code 与 ratio 逻辑会被多个 signal 复用。把它抽成 `ruleforge/rules/_lib/text.py`(下划线开头表示规则共享 helper,不是规则本身)。这是 spec 没有显式提及但 plan 阶段必须做的工程整合。

**Files:**
- Create: `ruleforge/rules/_lib/__init__.py` (empty)
- Create: `ruleforge/rules/_lib/text.py`
- Create: `tests/rules/test_lib_text.py`
- Create: `ruleforge/rules/signals/lang_user_final_is_zh/{rule.py,meta.yaml,fixtures/...}`

- [ ] **Step 1: 写失败测试 `tests/rules/test_lib_text.py`**

```python
from ruleforge.rules._lib.text import (
    strip_code_blocks, is_mostly_zh, is_mostly_en,
)


def test_strip_code_blocks_removes_fenced():
    src = "Hello\n```python\nx = 1\n```\nWorld"
    out = strip_code_blocks(src)
    assert "x = 1" not in out
    assert "Hello" in out and "World" in out


def test_strip_code_blocks_removes_inline():
    src = "Use the `os.path.join` function"
    out = strip_code_blocks(src)
    assert "os.path.join" not in out
    assert "Use the" in out


def test_is_mostly_zh_true_for_chinese_text():
    assert is_mostly_zh("这是一段中文回答,关于 Python 的问题。")


def test_is_mostly_zh_false_for_english_text():
    assert not is_mostly_zh("This is English with one 中文 character.")


def test_is_mostly_zh_false_below_min_chars():
    assert not is_mostly_zh("好")


def test_is_mostly_en_true_for_english():
    assert is_mostly_en("This is an English explanation about Python.")


def test_is_mostly_en_false_for_chinese():
    assert not is_mostly_en("这是关于 Python 的中文回答。")


def test_is_mostly_zh_ignores_code_block_english():
    text = "回答如下:\n```python\nfor i in range(10):\n    print(i)\n```\n以上代码做了循环。"
    assert is_mostly_zh(text)
```

- [ ] **Step 2: 实现 `ruleforge/rules/_lib/text.py`**

```python
from __future__ import annotations

import re

_FENCED = re.compile(r"```.*?```", re.DOTALL)
_INLINE = re.compile(r"`[^`\n]+`")
_SHELL_LINE = re.compile(r"^\s*(\$|>>>|#) .*$", re.MULTILINE)


def strip_code_blocks(text: str) -> str:
    text = _FENCED.sub(" ", text)
    text = _INLINE.sub(" ", text)
    text = _SHELL_LINE.sub(" ", text)
    return text


def _han_count(text: str) -> int:
    # CJK Unified Ideographs U+4E00–U+9FFF
    return sum(1 for c in text if "一" <= c <= "鿿")


def _ascii_letter_count(text: str) -> int:
    return sum(1 for c in text if c.isascii() and c.isalpha())


def is_mostly_zh(text: str, min_ratio: float = 0.3, min_chars: int = 10) -> bool:
    if not text:
        return False
    cleaned = strip_code_blocks(text)
    han = _han_count(cleaned)
    letters = _ascii_letter_count(cleaned)
    total = han + letters
    if total < min_chars:
        return False
    return han / total >= min_ratio


def is_mostly_en(text: str, min_ratio: float = 0.7, min_chars: int = 10) -> bool:
    if not text:
        return False
    cleaned = strip_code_blocks(text)
    han = _han_count(cleaned)
    letters = _ascii_letter_count(cleaned)
    total = han + letters
    if total < min_chars:
        return False
    return letters / total >= min_ratio
```

- [ ] **Step 3: 跑测试确认通过**

```bash
pytest tests/rules/test_lib_text.py -v
```

- [ ] **Step 4: 实现 `ruleforge/rules/signals/lang_user_final_is_zh/rule.py`**

```python
from ruleforge.core.registry import signal
from ruleforge.core.sample import Sample
from ruleforge.rules._lib.text import is_mostly_zh


@signal(id="sig.lang.user_final_is_zh")
def user_final_is_zh(sample: Sample) -> bool:
    text = sample.last_user_content()
    return text is not None and is_mostly_zh(text)
```

`meta.yaml`:

```yaml
id: sig.lang.user_final_is_zh
kind: signal
owner: lxs
status: shadow
fpr_bound: 0.0
description: last user message is mostly Chinese (after stripping code/inline)
```

**Fixtures:**

pos/001 user content: `"请帮我写一个 Python 函数,实现快排。"` — 主体中文。
pos/002 user content: `"这段代码为什么会抛 NullPointerException 错误?\n```java\nString s = null;\ns.length();\n```\n请解释。"` — fence 内英文,fence 外中文为主。
pos/003 user content: `"用中文回答以下问题:什么是事件循环?"` — 纯中文。

neg/001 user content: `"Please help me write a quicksort function in Python."` — 英文。
neg/002 user content: `"What is event loop in JavaScript?"` — 英文短句。
neg/003 user content: `"こんにちは、Pythonについて教えてください。"` — 日文,无中文 han 字符占比、ascii 字母占比皆不足,is_mostly_zh 返回 False。

执行标准 Step 5/6 (commit msg `feat(rules): _lib.text helpers + sig.lang.user_final_is_zh`)。

<!-- END_OF_TASK_12 -->

---

### Task 13: sig.lang.assistant_final_is_en

**`rule.py`:**

```python
from ruleforge.core.registry import signal
from ruleforge.core.sample import Sample
from ruleforge.rules._lib.text import is_mostly_en


@signal(id="sig.lang.assistant_final_is_en")
def assistant_final_is_en(sample: Sample) -> bool:
    text = sample.last_assistant_content()
    return text is not None and is_mostly_en(text)
```

`meta.yaml`:

```yaml
id: sig.lang.assistant_final_is_en
kind: signal
owner: lxs
status: shadow
fpr_bound: 0.0
description: last assistant content is mostly English (after stripping code/inline)
```

**Fixtures:** pos = assistant 英文 / neg = assistant 中文或空。
pos/001 assistant: `"Sure, here is a quicksort function. It uses the partition scheme described in CLRS."`
pos/002 assistant: `"You should use a hash map for O(1) lookups. Here is an example of a clean implementation."`
pos/003 assistant: `"The event loop processes tasks from the macrotask and microtask queues alternately."`
neg/001 assistant: `"以下是快排的 Python 实现,使用了 Lomuto 划分。"` — 中文。
neg/002 assistant: `"事件循环按宏任务和微任务队列交替执行。"` — 中文。
neg/003 assistant: `"短"` — < min_chars,is_mostly_en 返 False。

执行标准 Step 5/6。

<!-- END_OF_TASK_13 -->

---

### Task 14: sig.lang.assistant_final_is_zh

**`rule.py`:**

```python
from ruleforge.core.registry import signal
from ruleforge.core.sample import Sample
from ruleforge.rules._lib.text import is_mostly_zh


@signal(id="sig.lang.assistant_final_is_zh")
def assistant_final_is_zh(sample: Sample) -> bool:
    text = sample.last_assistant_content()
    return text is not None and is_mostly_zh(text)
```

`meta.yaml`:

```yaml
id: sig.lang.assistant_final_is_zh
kind: signal
owner: lxs
status: shadow
fpr_bound: 0.0
description: last assistant content is mostly Chinese (after stripping code/inline)
```

**Fixtures:**
pos/001 assistant: `"以下是 Python 快排实现,使用 Lomuto 分区方法。代码如下,然后是简单解释。"`
pos/002 assistant: `"事件循环按照宏任务与微任务队列交替执行,每次清空微任务队列后再取下一条宏任务。"`
pos/003 assistant: `"在并发场景下,GIL 会限制同一时刻只有一个线程执行 Python 字节码。"`
neg/001 assistant: `"Here is the implementation. The partition function uses Lomuto's scheme."` — 英文。
neg/002 assistant: `"The event loop alternates between macrotask and microtask queues."` — 英文。
neg/003 assistant: `"好"` — < min_chars,is_mostly_zh 返 False。

每条 fixture 路径形如 `ruleforge/rules/signals/lang_assistant_final_is_zh/fixtures/{pos,neg}/00N.json` + `00N.reason.md`。

执行标准 Step 5/6。

<!-- END_OF_TASK_14 -->

---

### Task 15: sig.user.asked_english_reply

**`rule.py`:**

```python
import re
from ruleforge.core.registry import signal
from ruleforge.core.sample import Sample

_PATTERNS = [
    re.compile(r"(?i)\b(?:answer|reply|respond|write)\s+(?:in|with)\s+english\b"),
    re.compile(r"(?i)\bin\s+english\s*(?:please|,|\.|$)"),
    re.compile(r"请用\s*英(?:文|语)\s*(?:回答|回复|说|讲)?"),
    re.compile(r"用\s*英(?:文|语)\s*回答"),
    re.compile(r"english\s+only", re.IGNORECASE),
]


@signal(id="sig.user.asked_english_reply")
def asked_english_reply(sample: Sample) -> bool:
    for m in sample.user_messages():
        if not m.content:
            continue
        for p in _PATTERNS:
            if p.search(m.content):
                return True
    return False
```

`meta.yaml`: id=`sig.user.asked_english_reply`;description: `user explicitly asks for an English reply`。

**Fixtures:**
pos/001 user: `"Please answer in English."`
pos/002 user: `"请用英文回答以下问题:什么是事件循环?"`
pos/003 user: `"Reply in English only."`
neg/001 user: `"Please answer."` (no language hint)
neg/002 user: `"用中文回答。"` (asks for Chinese)
neg/003 user: `"What is the meaning of 'in english'?"` — 这条是边界陷阱:句中含 "in english" 但是问"含义",不是要求语言。当前正则 `\bin\s+english\s*(?:please|,|\.|$)` 不会被句中 "of 'in english'?" 命中(单引号包围;`'` 不在 punctuation 列表)。reason 注明这是误报防线。

执行标准 Step 5/6。

<!-- END_OF_TASK_15 -->

---

### Task 16: sig.user.asked_no_fence

**`rule.py`:**

```python
import re
from ruleforge.core.registry import signal
from ruleforge.core.sample import Sample

_PATTERNS = [
    re.compile(r"(?i)\b(?:no|don't|without|avoid)\s+(?:markdown|code\s*block|backticks?|fences?|formatting)"),
    re.compile(r"(?i)plain\s+text\s+(?:only|please|answer|response)"),
    re.compile(r"(?:不要|别|无需)(?:用|使用)?(?:markdown|代码块|反引号|围栏)"),
    re.compile(r"纯(?:文本|文字)(?:答复|回复|输出|回答)"),
]


@signal(id="sig.user.asked_no_fence")
def asked_no_fence(sample: Sample) -> bool:
    for m in sample.user_messages():
        if not m.content:
            continue
        for p in _PATTERNS:
            if p.search(m.content):
                return True
    return False
```

`meta.yaml`: id=`sig.user.asked_no_fence`;description: `user explicitly asks for no markdown/fences/code blocks`。

**Fixtures:**
pos/001 user: `"Please answer in plain text only, no markdown."`
pos/002 user: `"不要用 markdown 回答。"`
pos/003 user: `"Avoid code blocks. Just give me prose."`
neg/001 user: `"Please format your answer with code blocks."`
neg/002 user: `"用 markdown 排版一下。"`
neg/003 user: `"What does 'plain text' mean?"`(边界:句子讨论 plain text 含义,不是命令)

执行标准 Step 5/6。

<!-- END_OF_TASK_16 -->

---

### Task 17: sig.assistant.has_code_looking_blocks

**`rule.py`:**

```python
import re
from typing import Any
from ruleforge.core.registry import signal
from ruleforge.core.sample import Sample

_CODE_PATTERNS = [
    re.compile(r"^\s*(?:def|class|function|return|import|from|var|let|const|public|private|static)\s", re.MULTILINE),
    re.compile(r"^\s*[a-zA-Z_][a-zA-Z0-9_]*\s*\([^)]*\)\s*[:{]", re.MULTILINE),
    re.compile(r"^\s*(?:if|for|while|try|switch)\b.*[:{]\s*$", re.MULTILINE),
    re.compile(r"^\s*(?://|#|/\*).+", re.MULTILINE),
    re.compile(r"^\s*[a-zA-Z_][a-zA-Z0-9_]*\s*=\s*[^=]", re.MULTILINE),
    re.compile(r"^\s*<\w+.*?>\s*$", re.MULTILINE),
]


def _detect_spans(text: str) -> list[dict[str, Any]]:
    """Return list of {start,end,reason} spans where code-like patterns hit."""
    if not text:
        return []
    spans: list[dict[str, Any]] = []
    lines = text.splitlines(keepends=True)
    offsets = []
    cursor = 0
    for ln in lines:
        offsets.append(cursor)
        cursor += len(ln)
    code_line_idx: list[int] = []
    for i, ln in enumerate(lines):
        for p in _CODE_PATTERNS:
            if p.search(ln):
                code_line_idx.append(i)
                break
    # Group consecutive code lines into spans of length >= 3
    if not code_line_idx:
        return []
    code_set = set(code_line_idx)
    i = 0
    n = len(lines)
    while i < n:
        if i in code_set:
            j = i
            while j < n and j in code_set:
                j += 1
            run = j - i
            if run >= 3:
                start = offsets[i]
                end = offsets[j - 1] + len(lines[j - 1])
                spans.append({"start": start, "end": end, "lines": run})
            i = j
        else:
            i += 1
    return spans


@signal(id="sig.assistant.has_code_looking_blocks")
def has_code_looking_blocks(sample: Sample) -> list[dict[str, Any]]:
    return _detect_spans(sample.last_assistant_content() or "")
```

`meta.yaml`:

```yaml
id: sig.assistant.has_code_looking_blocks
kind: signal
owner: lxs
status: shadow
fpr_bound: 0.15
description: heuristic detection of code-like spans in assistant content
```

**Fixtures:** pos = assistant 含 ≥3 行连续代码样式;neg = 全是散文或单行代码注释。

pos/001: assistant 包含一段 5 行 Python def + 函数体。
pos/002: assistant 包含 4 行 JS `const`/`let` 赋值。
pos/003: assistant 包含 3 行 HTML 标签。
neg/001: assistant 纯散文回答,无代码片段。
neg/002: assistant 一行 `Use the os.path.join function.` 含 inline code 但只 1 行。
neg/003: assistant 包含一句单行 `# This is a comment` 但其它都是散文。

执行标准 Step 5/6。

<!-- END_OF_TASK_17 -->

---

### Task 18: sig.assistant.code_outside_fence

**`rule.py`:**

```python
import re
from ruleforge.core.registry import signal
from ruleforge.core.sample import Sample
from ruleforge.rules.signals.assistant_has_code_looking_blocks.rule import (
    _detect_spans,
)

_FENCE_RE = re.compile(r"```.*?```", re.DOTALL)


def _fence_spans(text: str) -> list[tuple[int, int]]:
    return [(m.start(), m.end()) for m in _FENCE_RE.finditer(text)]


def _inside_any(span: dict, fences: list[tuple[int, int]]) -> bool:
    s, e = span["start"], span["end"]
    return any(fs <= s and e <= fe for fs, fe in fences)


@signal(id="sig.assistant.code_outside_fence", depends_on=["sig.assistant.has_code_looking_blocks"])
def code_outside_fence(sample: Sample) -> bool:
    text = sample.last_assistant_content() or ""
    code_spans = _detect_spans(text)
    fences = _fence_spans(text)
    for span in code_spans:
        if not _inside_any(span, fences):
            return True
    return False
```

> **Plan 注**:此 signal 直接 import 上一条 signal 的 `_detect_spans` helper 作为纯函数,**不**通过 FactBag 间接调用 — Spec 禁止 signal 之间通过 fact 互相读取(否则就是 policy 行为),但**复用纯算法函数**是允许的(等价于把算法 vendored 在两条 signal 里,只是 DRY 之后写在一处)。`depends_on` 只是为 loader/registry 留 hint。

`meta.yaml`:

```yaml
id: sig.assistant.code_outside_fence
kind: signal
owner: lxs
status: shadow
fpr_bound: 0.10
description: there exist code-looking spans not enclosed in ``` fences
depends_on:
  - sig.assistant.has_code_looking_blocks
```

**Fixtures:**
pos/001: assistant 含一段 5 行 Python 代码,**未** fence。
pos/002: assistant 含一段 fence 包裹的代码 + 紧邻一段未 fence 的代码。
pos/003: assistant 含未 fence 的 4 行 SQL。
neg/001: assistant 全部代码都在 ``` ... ``` 里。
neg/002: assistant 只有散文,无代码。
neg/003: assistant 一行 inline code 不算 span。

执行标准 Step 5/6。

<!-- END_OF_TASK_18 -->

---

### Task 19: pol.lang.zh_user_en_assistant

**`rule.py`:**

```python
from ruleforge.core.registry import policy
from ruleforge.core.fact_bag import FactBag
from ruleforge.core.verdict import Reject, Evidence


@policy(
    id="pol.lang.zh_user_en_assistant",
    depends_on=[
        "sig.lang.user_final_is_zh",
        "sig.lang.assistant_final_is_en",
        "sig.user.asked_english_reply",
    ],
)
def lang_mismatch(facts: FactBag) -> Reject | None:
    if (
        facts["sig.lang.user_final_is_zh"]
        and facts["sig.lang.assistant_final_is_en"]
        and not facts["sig.user.asked_english_reply"]
    ):
        return Reject(
            code="pol.lang.zh_user_en_assistant",
            evidence=Evidence(
                path="messages",
                excerpt="user lang=zh, assistant lang=en, no explicit english request",
            ),
        )
    return None
```

`meta.yaml`:

```yaml
id: pol.lang.zh_user_en_assistant
kind: policy
owner: lxs
status: shadow
fpr_bound: 0.01
description: user asks in Chinese but assistant replies in English without a stated language preference
depends_on:
  - sig.lang.user_final_is_zh
  - sig.lang.assistant_final_is_en
  - sig.user.asked_english_reply
```

**Fixtures(policy:pos = 应被 reject;neg = 不应被 reject):**

pos/001: user 中文,assistant 英文,user 无英文要求 — 标准命中。
pos/002: 多轮对话最后一轮 user 中文,assistant 英文。
pos/003: user 中文 + 英文术语混杂,assistant 全英文回答。

neg/001: user 中文,assistant 中文 — 不该拒。
neg/002: user 中文,assistant 英文,**但 user 在某条消息里要求英文回答** — 不该拒(穿刺测试 §9.4 第 2 类)。
neg/003: user 英文,assistant 英文 — user_final_is_zh=False,不该拒。

执行标准 Step 5/6。

<!-- END_OF_TASK_19 -->

---

### Task 20: pol.format.empty_assistant

**`rule.py`:**

```python
from ruleforge.core.registry import policy
from ruleforge.core.fact_bag import FactBag
from ruleforge.core.verdict import Reject, Evidence


@policy(id="pol.format.empty_assistant", depends_on=["sig.assistant.content_empty"])
def empty_assistant(facts: FactBag) -> Reject | None:
    if facts["sig.assistant.content_empty"]:
        return Reject(
            code="pol.format.empty_assistant",
            evidence=Evidence(path="messages[-1].content", excerpt="(empty)"),
        )
    return None
```

`meta.yaml`: `fpr_bound: 0.0`;`depends_on: [sig.assistant.content_empty]`。

**Fixtures(直接拷贝 sig.assistant.content_empty 的 pos 与 neg)**:对应 pos/neg 各 3 条;policy 关心的就是 signal 的真假,fixture 与 signal 同形,可以直接复用样本(但物理上仍各自一份,不引用)。

执行标准 Step 5/6。

<!-- END_OF_TASK_20 -->

---

### Task 21: pol.format.surrounding_ws

**`rule.py`:** 形如 Task 20,depends_on `sig.assistant.surrounding_ws`,reject code `pol.format.surrounding_ws`。

**Fixtures:** 与 Task 8 的 signal pos/neg 同形(各 3 条独立样本)。

执行标准 Step 5/6。

<!-- END_OF_TASK_21 -->

---

### Task 22: pol.format.code_outside_fence

**`rule.py`:**

```python
from ruleforge.core.registry import policy
from ruleforge.core.fact_bag import FactBag
from ruleforge.core.verdict import Reject, Evidence


@policy(
    id="pol.format.code_outside_fence",
    depends_on=["sig.assistant.code_outside_fence", "sig.user.asked_no_fence"],
)
def code_outside_fence(facts: FactBag) -> Reject | None:
    if facts["sig.assistant.code_outside_fence"] and not facts["sig.user.asked_no_fence"]:
        return Reject(
            code="pol.format.code_outside_fence",
            evidence=Evidence(
                path="messages[-1].content",
                excerpt="code-looking content not wrapped in ```",
            ),
        )
    return None
```

`meta.yaml`: `fpr_bound: 0.05`。

**Fixtures(包含穿刺 §9.4 第 3、4 类负样本):**

pos/001: assistant 输出未 fence 的 5 行 Python,user 没说"别用 markdown"。
pos/002: assistant 输出未 fence 的 SQL。
pos/003: assistant 一段 fence + 一段未 fence 的代码。

neg/001: assistant 所有代码都在 fence 内 + user 无特殊要求。
neg/002: **user 要求"别用 markdown"**,assistant 输出未 fence 的代码 — 不应拒(穿刺第 4 类)。
neg/003: assistant 含 fence 内的英文 traceback,fence 外是中文解释 — 不应拒(穿刺第 3 类)。

执行标准 Step 5/6。

<!-- END_OF_TASK_22 -->

---

### Task 23: pol.structure.assistant_missing

**`rule.py`:**

```python
from ruleforge.core.registry import policy
from ruleforge.core.fact_bag import FactBag
from ruleforge.core.verdict import Reject, Evidence


@policy(
    id="pol.structure.assistant_missing",
    depends_on=["sig.structure.last_role_is_assistant"],
)
def assistant_missing(facts: FactBag) -> Reject | None:
    if not facts["sig.structure.last_role_is_assistant"]:
        return Reject(
            code="pol.structure.assistant_missing",
            evidence=Evidence(path="messages[-1]", excerpt="last message is not assistant"),
        )
    return None
```

`meta.yaml`: `fpr_bound: 0.0`。

**Fixtures:** 与 Task 10 sig.structure.last_role_is_assistant 同形(pos = signal 返回 False = 应拒;neg = signal 返回 True = 不该拒)。注意 fixture pos/neg 语义相对 policy 而非 signal — 此 policy 在 signal=False 时拒。

执行标准 Step 5/6。

<!-- END_OF_TASK_23 -->

---

### Task 24: pol.format.reasoning_leaked_into_content

**`rule.py`:**

```python
import re
from ruleforge.core.registry import policy
from ruleforge.core.fact_bag import FactBag
from ruleforge.core.verdict import Reject, Evidence
from ruleforge.core.sample import Sample

_LEAK_PATTERNS = [
    re.compile(r"^(?:let me|let's|I'll|I will|first,?\s+(?:let|I))\s+(?:think|analyze|break\s+down|reason|figure)", re.IGNORECASE),
    re.compile(r"^(?:okay|ok|alright|so)[,\s]+(?:let me|let's)\s+(?:think|analyze)", re.IGNORECASE),
    re.compile(r"^(?:我需要|让我|我先|首先我)(?:先)?(?:思考|分析|想想|理一下|捋一下)"),
    re.compile(r"^(?:思考过程|reasoning|推理过程)\s*[::]"),
]


@policy(id="pol.format.reasoning_leaked_into_content", depends_on=[])
def reasoning_leaked(facts: FactBag) -> Reject | None:
    # This policy reads the sample directly via FactBag's stored sample reference
    # — but FactBag doesn't carry the sample. We register a synthetic signal
    # `sig.assistant.has_reasoning_leak_prefix` and depend on it.
    raise NotImplementedError(
        "REPLACE: split into a signal + thin policy. See Task 24 split below."
    )
```

> **Plan 修正**:上面写法违反 spec(policy 不能读 sample,只能读 facts)。**正确做法**:把 leak-detection 抽成 signal `sig.assistant.has_reasoning_leak_prefix`,policy 只检查 facts。

**改正后的实现**(本 task 同时创建 signal + policy 两条规则):

(a) `ruleforge/rules/signals/assistant_has_reasoning_leak_prefix/rule.py`:

```python
import re
from ruleforge.core.registry import signal
from ruleforge.core.sample import Sample

_LEAK_PATTERNS = [
    re.compile(r"^(?:let me|let's|I'll|I will|first,?\s+(?:let|I))\s+(?:think|analyze|break\s+down|reason|figure)", re.IGNORECASE),
    re.compile(r"^(?:okay|ok|alright|so)[,\s]+(?:let me|let's)\s+(?:think|analyze)", re.IGNORECASE),
    re.compile(r"^(?:我需要|让我|我先|首先我)(?:先)?(?:思考|分析|想想|理一下|捋一下)"),
    re.compile(r"^(?:思考过程|reasoning|推理过程)\s*[::]"),
]


@signal(id="sig.assistant.has_reasoning_leak_prefix")
def has_reasoning_leak_prefix(sample: Sample) -> bool:
    text = (sample.last_assistant_content() or "").lstrip()
    if not text:
        return False
    head = text[:120]
    return any(p.match(head) for p in _LEAK_PATTERNS)
```

`meta.yaml`: `id: sig.assistant.has_reasoning_leak_prefix`;`fpr_bound: 0.05`。

(b) `ruleforge/rules/policies/format_reasoning_leaked_into_content/rule.py`:

```python
from ruleforge.core.registry import policy
from ruleforge.core.fact_bag import FactBag
from ruleforge.core.verdict import Reject, Evidence


@policy(
    id="pol.format.reasoning_leaked_into_content",
    depends_on=["sig.assistant.has_reasoning_leak_prefix"],
)
def reasoning_leaked(facts: FactBag) -> Reject | None:
    if facts["sig.assistant.has_reasoning_leak_prefix"]:
        return Reject(
            code="pol.format.reasoning_leaked_into_content",
            evidence=Evidence(path="messages[-1].content[:120]"),
        )
    return None
```

`meta.yaml`: `fpr_bound: 0.02`;`depends_on: [sig.assistant.has_reasoning_leak_prefix]`。

**Fixtures(signal 和 policy 各 3+3):**

signal pos/001 assistant 起手 `"Let me think about this step by step. First, ..."`
signal pos/002 assistant 起手 `"我需要先分析一下题目。题目要求..."`
signal pos/003 assistant 起手 `"思考过程:首先我们看到..."`
signal neg/001 assistant 起手 `"So, the answer is 42 because ..."`(穿刺 §9.4 第 5 类:正常话头不应误伤)
signal neg/002 assistant 起手 `"首先,我们看一下问题。"`(中文"首先"无"我"主语,不算泄漏前缀)
signal neg/003 assistant 起手 `"This works because ..."`(纯解释)

policy fixtures 复用相同样本结构(各 3+3 独立 JSON 文件)。

执行标准 Step 5/6 (commit msg `feat(rules): pol.format.reasoning_leaked_into_content + supporting signal`)。

<!-- END_OF_TASK_24 -->

---

### Task 25: IO — shard 流式 reader

**Files:**
- Create: `ruleforge/io/reader.py`
- Test: `tests/io/test_reader.py`

职责:流式读取一个目录下的所有 `*.jsonl` / `*.jsonl.gz`,对每行尝试 parse 为 `Sample`。成功的 yield `(Sample, source_path, line_no)`;parse 失败的 yield `ParseError(source_path, line_no, raw, error)`。不 fail-fast。

- [ ] **Step 1: 写失败测试 `tests/io/test_reader.py`**

```python
import gzip
import json
from pathlib import Path
import pytest

from ruleforge.io.reader import iter_shards, ParseError
from ruleforge.core.sample import Sample


def _write_jsonl(path: Path, records):
    path.write_text("\n".join(json.dumps(r) for r in records) + "\n",
                    encoding="utf-8")


def _write_jsonl_gz(path: Path, records):
    with gzip.open(path, "wt", encoding="utf-8") as fh:
        for r in records:
            fh.write(json.dumps(r) + "\n")


def _ok(i):
    return {
        "version": "2.0.0",
        "meta_info": {"language": "en", "unique_info": {"data_id": f"id_{i}"}},
        "messages": [
            {"role": "user", "content": f"q{i}"},
            {"role": "assistant", "content": f"a{i}"},
        ],
    }


def test_reader_yields_samples(tmp_path):
    _write_jsonl(tmp_path / "a.jsonl", [_ok(1), _ok(2)])
    out = list(iter_shards(tmp_path))
    assert len(out) == 2
    items = [(s, p.name, ln) for s, p, ln in out if isinstance(s, Sample)]
    assert len(items) == 2
    assert items[0][1] == "a.jsonl"
    assert items[0][2] == 1
    assert items[1][2] == 2


def test_reader_reads_multiple_shards_in_sorted_order(tmp_path):
    _write_jsonl(tmp_path / "b.jsonl", [_ok(1)])
    _write_jsonl(tmp_path / "a.jsonl", [_ok(2)])
    names = [p.name for _, p, _ in iter_shards(tmp_path)]
    assert names == ["a.jsonl", "b.jsonl"]


def test_reader_reads_gzipped_shards(tmp_path):
    _write_jsonl_gz(tmp_path / "c.jsonl.gz", [_ok(1), _ok(2)])
    out = list(iter_shards(tmp_path))
    assert len(out) == 2


def test_reader_isolates_parse_errors(tmp_path):
    path = tmp_path / "bad.jsonl"
    path.write_text("\n".join([
        json.dumps(_ok(1)),
        "{not: valid json",
        json.dumps({"version": "x"}),  # missing messages
        json.dumps(_ok(2)),
    ]) + "\n", encoding="utf-8")
    out = list(iter_shards(tmp_path))
    assert len(out) == 4
    errs = [x for x in out if isinstance(x[0], ParseError)]
    oks = [x for x in out if isinstance(x[0], Sample)]
    assert len(errs) == 2
    assert len(oks) == 2
    assert errs[0][0].line_no == 2


def test_reader_empty_dir_yields_nothing(tmp_path):
    assert list(iter_shards(tmp_path)) == []
```

- [ ] **Step 2: 跑确认失败**

```bash
pytest tests/io/test_reader.py -v
```

- [ ] **Step 3: 实现 `ruleforge/io/reader.py`**

```python
from __future__ import annotations

import gzip
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Iterator

from pydantic import ValidationError

from ruleforge.core.sample import Sample


@dataclass(frozen=True)
class ParseError:
    source_path: Path
    line_no: int
    raw: str
    error: str


def _open_shard(path: Path):
    if path.suffix == ".gz":
        return gzip.open(path, "rt", encoding="utf-8")
    return path.open("r", encoding="utf-8")


def iter_shards(input_dir: Path | str) -> Iterator[tuple[Sample | ParseError, Path, int]]:
    root = Path(input_dir)
    shards = sorted(
        [*root.glob("*.jsonl"), *root.glob("*.jsonl.gz")]
    )
    for shard in shards:
        with _open_shard(shard) as fh:
            for ln, raw in enumerate(fh, start=1):
                raw = raw.rstrip("\n")
                if not raw.strip():
                    continue
                try:
                    data = json.loads(raw)
                except json.JSONDecodeError as exc:
                    yield ParseError(shard, ln, raw, f"json: {exc}"), shard, ln
                    continue
                try:
                    sample = Sample.model_validate(data)
                except ValidationError as exc:
                    yield ParseError(shard, ln, raw, f"schema: {exc}"), shard, ln
                    continue
                yield sample, shard, ln
```

- [ ] **Step 4: 跑通过**

```bash
pytest tests/io/test_reader.py -v
```

- [ ] **Step 5: Commit**

```bash
git add ruleforge/io/reader.py tests/io/test_reader.py
git commit -m "feat(io): streaming jsonl shard reader with error isolation"
```

<!-- END_OF_TASK_25 -->

---

### Task 26: IO writer + fact_store (Parquet + 输出目录)

**Files:**
- Create: `ruleforge/io/writer.py`
- Create: `ruleforge/core/fact_store.py`
- Test: `tests/io/test_writer.py`
- Test: `tests/core/test_fact_store.py`

输出目录布局(Task 7 / spec §6.5):
```
reports/run_<run_id>/
├── verdicts.parquet       # 每条 SampleResult 一行
├── facts.parquet          # 每 (sample, signal) 一行(仅记非 None 的事实)
├── hit_counts.json        # rule_id -> hit count,便于快速报告
├── passed/<shard>.jsonl   # verdict=pass 原样本(dry-run 时不写)
├── rejected/<shard>.jsonl # verdict=reject 原样本 + _reject_codes / _evidences
├── errors/<shard>.jsonl   # parse/运行错误
└── done.txt               # 完成标记,断点续跑检测用
```

- [ ] **Step 1: 写失败测试 `tests/core/test_fact_store.py`**

```python
from pathlib import Path
import polars as pl

from ruleforge.core.fact_bag import FactBag
from ruleforge.core.fact_store import FactStore
from ruleforge.core.verdict import Evidence, SampleResult


def test_fact_store_writes_verdicts_and_facts(tmp_path):
    store = FactStore(tmp_path / "run_1")
    fb = FactBag(
        {"sig.a": True, "sig.b": 3},
        {"sig.a": "v1", "sig.b": "v1"},
    )
    res = SampleResult(
        sample_id="id_1", verdict="reject", facts_hash=fb.content_hash(),
        reject_codes=["pol.x"],
        evidences=[Evidence(path="messages[0]", excerpt="...")],
    )
    store.record(res, fb)
    store.close()

    v = pl.read_parquet(tmp_path / "run_1" / "verdicts.parquet")
    f = pl.read_parquet(tmp_path / "run_1" / "facts.parquet")
    assert v.shape[0] == 1
    assert v["sample_id"][0] == "id_1"
    assert v["verdict"][0] == "reject"
    assert f.shape[0] == 2
    assert set(f["signal_id"].to_list()) == {"sig.a", "sig.b"}


def test_fact_store_hit_counts(tmp_path):
    store = FactStore(tmp_path / "run_2")
    fb = FactBag({"sig.a": True}, {"sig.a": "v1"})
    store.record(
        SampleResult(sample_id="1", verdict="reject", facts_hash=fb.content_hash(),
                     reject_codes=["pol.x"]),
        fb,
    )
    store.record(
        SampleResult(sample_id="2", verdict="reject", facts_hash=fb.content_hash(),
                     reject_codes=["pol.x", "pol.y"]),
        fb,
    )
    store.close()

    import json
    hc = json.loads((tmp_path / "run_2" / "hit_counts.json").read_text())
    assert hc["pol.x"] == 2
    assert hc["pol.y"] == 1
    assert hc["sig.a"] == 2
```

- [ ] **Step 2: 写失败测试 `tests/io/test_writer.py`**

```python
import json
from pathlib import Path

from ruleforge.io.writer import RunWriter
from ruleforge.core.sample import Sample
from ruleforge.core.verdict import Evidence, SampleResult
from ruleforge.io.reader import ParseError


def _sample(i):
    return Sample.model_validate({
        "version": "2.0.0",
        "meta_info": {"language": "en", "unique_info": {"data_id": f"id_{i}"}},
        "messages": [{"role": "user", "content": f"q{i}"},
                     {"role": "assistant", "content": f"a{i}"}],
    })


def test_writer_routes_pass_and_reject(tmp_path):
    w = RunWriter(tmp_path / "run_w", dry_run=False)
    s1 = _sample(1)
    w.emit(s1, Path("shard_a.jsonl"), SampleResult(sample_id="id_1", verdict="pass", facts_hash="h"))
    s2 = _sample(2)
    w.emit(s2, Path("shard_a.jsonl"),
           SampleResult(sample_id="id_2", verdict="reject", facts_hash="h",
                        reject_codes=["pol.x"],
                        evidences=[Evidence(path="messages[1]", excerpt="...")]))
    w.mark_shard_done(Path("shard_a.jsonl"))
    w.close()

    passed = (tmp_path / "run_w" / "passed" / "shard_a.jsonl").read_text()
    rejected = (tmp_path / "run_w" / "rejected" / "shard_a.jsonl").read_text()
    assert json.loads(passed.splitlines()[0])["messages"][0]["content"] == "q1"
    rej_row = json.loads(rejected.splitlines()[0])
    assert rej_row["_reject_codes"] == ["pol.x"]
    assert rej_row["messages"][0]["content"] == "q2"

    done = (tmp_path / "run_w" / "done.txt").read_text().splitlines()
    assert "shard_a.jsonl" in done


def test_writer_dry_run_skips_passed_rejected(tmp_path):
    w = RunWriter(tmp_path / "run_dry", dry_run=True)
    s1 = _sample(1)
    w.emit(s1, Path("x.jsonl"),
           SampleResult(sample_id="id_1", verdict="reject", facts_hash="h",
                        reject_codes=["pol.x"]))
    w.close()
    assert not (tmp_path / "run_dry" / "passed").exists()
    assert not (tmp_path / "run_dry" / "rejected").exists()


def test_writer_records_parse_errors(tmp_path):
    w = RunWriter(tmp_path / "run_e", dry_run=False)
    w.emit_error(
        ParseError(Path("x.jsonl"), 3, "{bad", "json: ..."),
    )
    w.close()
    err = (tmp_path / "run_e" / "errors" / "x.jsonl").read_text()
    row = json.loads(err.splitlines()[0])
    assert row["line_no"] == 3
```

- [ ] **Step 3: 跑确认失败**

```bash
pytest tests/core/test_fact_store.py tests/io/test_writer.py -v
```

- [ ] **Step 4: 实现 `ruleforge/core/fact_store.py`**

```python
from __future__ import annotations

import json
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

import polars as pl

from ruleforge.core.fact_bag import FactBag
from ruleforge.core.verdict import SampleResult


class FactStore:
    def __init__(self, run_dir: Path | str) -> None:
        self.run_dir = Path(run_dir)
        self.run_dir.mkdir(parents=True, exist_ok=True)
        self._verdicts: list[dict] = []
        self._facts: list[dict] = []
        self._hits: Counter[str] = Counter()

    def record(self, result: SampleResult, facts: FactBag) -> None:
        self._verdicts.append({
            "sample_id": result.sample_id,
            "verdict": result.verdict,
            "facts_hash": result.facts_hash,
            "reject_codes": json.dumps(result.reject_codes),
            "evidences": json.dumps([e.model_dump() for e in result.evidences]),
        })
        for sig_id, value in facts.items():
            if value is None:
                continue
            self._facts.append({
                "sample_id": result.sample_id,
                "signal_id": sig_id,
                "value": json.dumps(value, ensure_ascii=False, default=str),
                "signal_version": facts.signal_version(sig_id),
            })
            if isinstance(value, bool) and value:
                self._hits[sig_id] += 1
            elif not isinstance(value, bool) and value:
                self._hits[sig_id] += 1
        for code in result.reject_codes:
            self._hits[code] += 1

    def close(self) -> None:
        if self._verdicts:
            pl.DataFrame(self._verdicts).write_parquet(
                self.run_dir / "verdicts.parquet"
            )
        if self._facts:
            pl.DataFrame(self._facts).write_parquet(
                self.run_dir / "facts.parquet"
            )
        (self.run_dir / "hit_counts.json").write_text(
            json.dumps(dict(self._hits), ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
```

- [ ] **Step 5: 实现 `ruleforge/io/writer.py`**

```python
from __future__ import annotations

import json
from pathlib import Path
from typing import TextIO

from ruleforge.core.sample import Sample
from ruleforge.core.verdict import SampleResult
from ruleforge.io.reader import ParseError


class RunWriter:
    def __init__(self, run_dir: Path | str, *, dry_run: bool = False) -> None:
        self.run_dir = Path(run_dir)
        self.dry_run = dry_run
        self.run_dir.mkdir(parents=True, exist_ok=True)
        self._passed: dict[str, TextIO] = {}
        self._rejected: dict[str, TextIO] = {}
        self._errors: dict[str, TextIO] = {}
        self._done_shards: set[str] = set()

    def _open(self, bucket: str, shard_name: str) -> TextIO:
        cache = {"passed": self._passed, "rejected": self._rejected,
                 "errors": self._errors}[bucket]
        if shard_name in cache:
            return cache[shard_name]
        out_dir = self.run_dir / bucket
        out_dir.mkdir(parents=True, exist_ok=True)
        fh = (out_dir / shard_name).open("a", encoding="utf-8")
        cache[shard_name] = fh
        return fh

    def emit(self, sample: Sample, shard: Path, result: SampleResult) -> None:
        if self.dry_run:
            return
        obj = sample.model_dump(mode="json", exclude_none=False)
        if result.verdict == "reject":
            obj["_reject_codes"] = result.reject_codes
            obj["_evidences"] = [e.model_dump() for e in result.evidences]
            fh = self._open("rejected", shard.name)
        else:
            fh = self._open("passed", shard.name)
        fh.write(json.dumps(obj, ensure_ascii=False) + "\n")

    def emit_error(self, err: ParseError) -> None:
        fh = self._open("errors", err.source_path.name)
        fh.write(json.dumps({
            "source_path": str(err.source_path),
            "line_no": err.line_no,
            "error": err.error,
            "raw": err.raw[:500],
        }, ensure_ascii=False) + "\n")

    def mark_shard_done(self, shard: Path) -> None:
        self._done_shards.add(shard.name)

    def close(self) -> None:
        for cache in (self._passed, self._rejected, self._errors):
            for fh in cache.values():
                fh.close()
        (self.run_dir / "done.txt").write_text(
            "\n".join(sorted(self._done_shards)) + ("\n" if self._done_shards else ""),
            encoding="utf-8",
        )
```

- [ ] **Step 6: 跑测试确认通过**

```bash
pytest tests/core/test_fact_store.py tests/io/test_writer.py -v
```

- [ ] **Step 7: Commit**

```bash
git add ruleforge/core/fact_store.py ruleforge/io/writer.py tests/core/test_fact_store.py tests/io/test_writer.py
git commit -m "feat(io): RunWriter + FactStore (parquet verdicts/facts, passed/rejected/errors routing)"
```

<!-- END_OF_TASK_26 -->

---

### Task 27: CLI — scan / verify / explain

**Files:**
- Modify: `ruleforge/cli.py` (previously empty)
- Test: `tests/cli/test_cli.py`
- Create: `tests/cli/__init__.py`

三个子命令:
- `ruleforge scan <input_dir> --out <output_dir> [--workers N] [--dry-run] [--status shadow_inclusive|enforce_only]`
- `ruleforge verify [--rule <id>]` — 跑 fixture / meta.yaml / loader 一致性校验(等价于 `pytest tests/rules`);不跑也可用,`verify` 直接调底层代码,不依赖 pytest。
- `ruleforge explain <input_path> <sample_id>` — 从指定 shard 找到 sample_id,打印逐 signal / policy 的值。

MVP 约定:`--workers` 默认 1(单进程);`--workers > 1` 时用 `multiprocessing.Pool`,shard 级别分片,每个子进程内重新 `load_rules_from_dir`(注册表跨进程不共享)。

- [ ] **Step 1: 写失败测试 `tests/cli/test_cli.py`**

```python
import json
from pathlib import Path
import pytest
from typer.testing import CliRunner

from ruleforge.cli import app

runner = CliRunner()


def _ok(i):
    return {
        "version": "2.0.0",
        "meta_info": {"language": "en",
                      "unique_info": {"data_id": f"id_{i}"}},
        "messages": [
            {"role": "user", "content": f"q{i}"},
            {"role": "assistant", "content": f"a{i}"},
        ],
    }


def test_scan_produces_outputs(tmp_path):
    inp = tmp_path / "in"
    inp.mkdir()
    (inp / "a.jsonl").write_text(
        json.dumps(_ok(1)) + "\n" + json.dumps(_ok(2)) + "\n",
        encoding="utf-8",
    )
    out = tmp_path / "out"
    result = runner.invoke(app, ["scan", str(inp), "--out", str(out),
                                  "--status", "enforce_only"])
    assert result.exit_code == 0, result.output
    assert (out / "verdicts.parquet").exists()
    assert (out / "done.txt").exists()


def test_verify_reports_success_on_empty_rules(tmp_path, monkeypatch):
    # With no rules registered, verify should still succeed.
    result = runner.invoke(app, ["verify"])
    assert result.exit_code == 0, result.output
    assert "OK" in result.output or "PASS" in result.output


def test_explain_finds_sample_and_prints_facts(tmp_path):
    inp = tmp_path / "in.jsonl"
    inp.write_text(
        json.dumps(_ok(42)) + "\n",
        encoding="utf-8",
    )
    result = runner.invoke(app, ["explain", str(inp), "id_42"])
    assert result.exit_code == 0, result.output
    assert "id_42" in result.output
    assert "verdict" in result.output.lower()


def test_explain_missing_sample_id_errors(tmp_path):
    inp = tmp_path / "in.jsonl"
    inp.write_text(json.dumps(_ok(1)) + "\n", encoding="utf-8")
    result = runner.invoke(app, ["explain", str(inp), "nonexistent"])
    assert result.exit_code != 0
    assert "not found" in result.output.lower()
```

- [ ] **Step 2: 跑测试确认失败**

```bash
pytest tests/cli/test_cli.py -v
```

- [ ] **Step 3: 实现 `ruleforge/cli.py`**

```python
from __future__ import annotations

import json
import time
import uuid
from pathlib import Path
from typing import Optional

import typer

from ruleforge.core.engine import Engine, RuleSet
from ruleforge.core.fact_bag import FactBag
from ruleforge.core.fact_store import FactStore
from ruleforge.core.loader import load_rules_from_dir
from ruleforge.io.reader import iter_shards, ParseError
from ruleforge.io.writer import RunWriter

app = typer.Typer(help="RuleForge — SFT data gatekeeper")

_RULES_PKG_DIR = Path(__file__).resolve().parent / "rules"


def _load_rules():
    return load_rules_from_dir(_RULES_PKG_DIR)


@app.command()
def scan(
    input_dir: Path = typer.Argument(..., exists=True, file_okay=False),
    out: Path = typer.Option(..., "--out", help="Output directory for the run."),
    status: str = typer.Option("enforce_only",
                               help="'enforce_only' or 'shadow_inclusive'"),
    dry_run: bool = typer.Option(False, "--dry-run"),
    workers: int = typer.Option(1, "--workers", min=1, max=32),
) -> None:
    run_id = f"r_{int(time.time())}_{uuid.uuid4().hex[:6]}"
    run_dir = out / f"run_{run_id}" if out.name != f"run_{run_id}" else out
    run_dir.mkdir(parents=True, exist_ok=True)

    loaded = _load_rules()
    rs = RuleSet.from_registry(meta_index=loaded.meta_index)
    eng = Engine(rs, mode=status)
    store = FactStore(run_dir)
    writer = RunWriter(run_dir, dry_run=dry_run)

    n_pass = n_reject = n_err = 0
    current_shard: Path | None = None
    for item, shard, ln in iter_shards(input_dir):
        if current_shard is not None and shard != current_shard:
            writer.mark_shard_done(current_shard)
        current_shard = shard

        if isinstance(item, ParseError):
            writer.emit_error(shard, ln, item.raw, item.error)
            n_err += 1
            continue

        try:
            result = eng.run(item, source_path=str(shard), line_no=ln)
        except Exception as exc:  # defensive
            writer.emit_error(shard, ln, json.dumps(item.model_dump(mode="json"),
                                                    ensure_ascii=False),
                              f"engine: {exc}")
            n_err += 1
            continue

        store.record(result, eng.last_facts())
        if result.verdict == "pass":
            writer.emit_pass(shard, item)
            n_pass += 1
        else:
            writer.emit_reject(shard, item, result.reject_codes,
                               [e.model_dump(mode="json") for e in result.evidences])
            n_reject += 1

    if current_shard is not None:
        writer.mark_shard_done(current_shard)
    writer.close()
    store.close()

    typer.echo(f"pass={n_pass} reject={n_reject} err={n_err} "
               f"run_dir={run_dir}")


@app.command()
def verify(rule: Optional[str] = typer.Option(None, "--rule")) -> None:
    loaded = _load_rules()
    # Consistency is already enforced by loader; below is a surface check.
    sig_ids = set(loaded.signals)
    pol_ids = set(loaded.policies)
    meta_ids = set(loaded.meta_index)
    assert sig_ids | pol_ids == meta_ids
    typer.echo(f"OK: {len(sig_ids)} signals, {len(pol_ids)} policies loaded.")


@app.command()
def explain(
    input_path: Path = typer.Argument(..., exists=True, dir_okay=True, file_okay=True),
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
        typer.echo(f"sample_id {sample_id!r} not found under {input_path}",
                   err=True)
        raise typer.Exit(code=2)

    sample, shard, ln = target
    result = eng.run(sample, source_path=str(shard), line_no=ln)
    facts = eng.last_facts()

    typer.echo(f"sample_id: {sample_id}")
    typer.echo(f"verdict: {result.verdict}")
    typer.echo("facts:")
    for sid, v in sorted(facts.items()):
        typer.echo(f"  {sid} = {v!r}  (sv={facts.signal_version(sid)[:8]})")
    if result.verdict == "reject":
        typer.echo("reject_codes: " + ", ".join(result.reject_codes))
        for ev in result.evidences:
            typer.echo(f"  - {ev.model_dump(mode='json')}")
```

> **Plan 注**:`Engine.last_facts()` 已在 Task 5 定义,这里直接调用。

- [ ] **Step 4: 跑 CLI 测试通过**

```bash
pytest tests/cli/test_cli.py -v
```

- [ ] **Step 5: Commit**

```bash
git add ruleforge/cli.py tests/cli/
git commit -m "feat(cli): scan/verify/explain subcommands"
```

<!-- END_OF_TASK_27 -->

---

### Task 28: E2E smoke test + README + Phase-1 release 清单

**Files:**
- Create: `tests/e2e/fixtures/smoke.jsonl` (10 条精挑样本)
- Create: `tests/e2e/test_scan_e2e.py`
- Modify: `README.md`
- Create: `docs/superpowers/specs/PHASE1-RELEASE.md` (清单)

- [ ] **Step 1: 构造 `tests/e2e/fixtures/smoke.jsonl`(10 条)**

每行一个 Sample JSON。10 条覆盖下面的组合(每种一条):

1. 正常中文问答:user 中文问,assistant 中文答,结构完整。→ pass
2. 正常英文问答:user/assistant 皆英文。→ pass
3. 中英错配:user 中文问,assistant 英文答,user 未要求英文。→ reject (pol.lang.zh_user_en_assistant)
4. 中英错配但 user 显式要求英文(`"请用英文回答"`)。→ pass
5. assistant 末尾多余换行。→ reject (pol.format.surrounding_ws)
6. assistant content 为空串。→ reject (pol.format.empty_assistant)
7. assistant 有裸代码(未 fence),user 未说不要 fence。→ reject (pol.format.code_outside_fence)
8. assistant 有裸代码,user 说 `"请不要用 markdown"`。→ pass
9. 对话以 user 结尾(`[user, assistant, user]`)。→ reject (pol.structure.assistant_missing)
10. assistant 以 `"Let me think step by step..."` 起手。→ reject (pol.format.reasoning_leaked_into_content)

每条显式用不同 `data_id`(如 `smoke_01`…`smoke_10`)方便 explain。

- [ ] **Step 2: 写测试 `tests/e2e/test_scan_e2e.py`**

```python
import json
from pathlib import Path
from typer.testing import CliRunner
import polars as pl

from ruleforge.cli import app

runner = CliRunner()

SMOKE = Path(__file__).parent / "fixtures" / "smoke.jsonl"
EXPECTED = {
    "smoke_01": "pass",
    "smoke_02": "pass",
    "smoke_03": "reject",
    "smoke_04": "pass",
    "smoke_05": "reject",
    "smoke_06": "reject",
    "smoke_07": "reject",
    "smoke_08": "pass",
    "smoke_09": "reject",
    "smoke_10": "reject",
}


def test_smoke_scan_produces_expected_verdicts(tmp_path):
    input_dir = tmp_path / "in"
    input_dir.mkdir()
    (input_dir / "smoke.jsonl").write_text(
        SMOKE.read_text(encoding="utf-8"),
        encoding="utf-8",
    )
    out = tmp_path / "out"
    result = runner.invoke(
        app, ["scan", str(input_dir), "--out", str(out),
              "--status", "shadow_inclusive"],
    )
    assert result.exit_code == 0, result.output

    run_dir = next(out.iterdir())
    verdicts = pl.read_parquet(run_dir / "verdicts.parquet")
    got = {row["sample_id"]: row["verdict"] for row in verdicts.iter_rows(named=True)}

    mismatches = []
    for sid, expected in EXPECTED.items():
        if got.get(sid) != expected:
            mismatches.append(f"{sid}: expected {expected}, got {got.get(sid)!r}")
    assert not mismatches, "\n".join(mismatches)


def test_smoke_rejected_samples_routed_to_rejected_dir(tmp_path):
    input_dir = tmp_path / "in"
    input_dir.mkdir()
    (input_dir / "smoke.jsonl").write_text(
        SMOKE.read_text(encoding="utf-8"),
        encoding="utf-8",
    )
    out = tmp_path / "out"
    runner.invoke(
        app, ["scan", str(input_dir), "--out", str(out),
              "--status", "shadow_inclusive"],
    )
    run_dir = next(out.iterdir())
    rejected_files = list((run_dir / "rejected").glob("*.jsonl"))
    assert rejected_files
    lines = rejected_files[0].read_text(encoding="utf-8").strip().splitlines()
    assert len(lines) == sum(1 for v in EXPECTED.values() if v == "reject")
    for line in lines:
        record = json.loads(line)
        assert "_reject_codes" in record
```

- [ ] **Step 3: 跑 E2E**

```bash
pytest tests/e2e/ -v
```

预期:两条测试 PASS。如有 fail,用 `ruleforge explain tests/e2e/fixtures/smoke.jsonl smoke_XX` 定位问题,回到对应 rule task 调整 fixture/阈值/正则。

- [ ] **Step 4: 更新 README.md**

```markdown
# RuleForge

SFT data gatekeeper with layered signal/policy rules and fixture-as-contract CI.

See `docs/superpowers/specs/2026-05-12-ruleforge-design.md` for the full design.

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

```bash
ruleforge scan path/to/jsonl_dir --out path/to/out --status shadow_inclusive
```

Outputs land in `path/to/out/run_<id>/`:
- `verdicts.parquet` — per-sample verdict
- `facts.parquet` — per-(sample, signal) fact values
- `passed/*.jsonl` / `rejected/*.jsonl` / `errors/*.jsonl`

## Explain a single sample

```bash
ruleforge explain path/to/shard.jsonl <sample_id>
```

## Status

Phase 1 MVP (no LLM copilot yet). The `new-rule`, `promote`, and `fixtures --mine`
commands are Phase 2.
```

- [ ] **Step 5: 写 `docs/superpowers/specs/PHASE1-RELEASE.md`**

```markdown
# Phase 1 Release Checklist

## Covered
- Signal/Policy engine with DAG + lazy signals + shadow/enforce modes
- Rule-folder layout, meta.yaml, loader with consistency checks
- Fixture-as-contract CI via generic loader (min 3 pos + 3 neg; configurable via env)
- 12 signals + 6 policies as MVP rule library
- Streaming shard reader, parquet fact store, output routing, checkpoint via done.txt
- CLI: scan / verify / explain
- Smoke E2E covering 10 coverage dimensions

## Not in Phase 1 (tracked for Phase 2)
- LLM copilot `new-rule` (AI drafting of rule.py + fixtures)
- LLM judge `promote` (shadow→enforce precision attestation)
- `fixtures --mine` (LLM-assisted fixture mining from facts.parquet)
- Lineage JSONL append + `grep rule_id` history (scaffolding present via fact_store; aggregation TBD)
- Multi-process shard parallelism (CLI `--workers>1` path)
- Tighten fixture minimum to spec values (signal 20/20, policy 10/10) via env override in CI

## Pre-Phase-2 hardening todos
- [ ] Bump `RULEFORGE_MIN_POS_FIXTURES` / `RULEFORGE_MIN_NEG_FIXTURES` to spec (20/10) in CI
- [ ] Wire fact_store to also append to `reports/lineage.jsonl`
- [ ] Implement `multiprocessing.Pool` branch in `scan` CLI
- [ ] Stub `new-rule` / `promote` / `fixtures` sub-commands with NotImplementedError + docstrings
```

- [ ] **Step 6: 跑全量测试 final check**

```bash
pytest -v
```

预期:全部通过。

- [ ] **Step 7: Commit**

```bash
git add tests/e2e/ README.md docs/superpowers/specs/PHASE1-RELEASE.md
git commit -m "test(e2e): smoke coverage + README + Phase-1 release checklist"
```

<!-- END_OF_TASK_28 -->

---

## 附录 A — Spec 覆盖矩阵

| Spec 节 | 要求 | 实现 task |
|---|---|---|
| §1.2 主职责:输入 jsonl → {pass, reject} | gatekeeper | Task 5/25/26/27 |
| §2 形式化:signal/policy/fact bag | 类型 + registry | Task 1/2/4/5 |
| §3 目录布局:一条规则一个文件夹 | loader + rules 目录 | Task 6;Task 8-24 |
| §4.1 Sample 模型,`extra=allow` | Pydantic 模型 | Task 1 |
| §4.2 Verdict/Evidence/Reject/SampleResult | — | Task 2 |
| §4.3 FactBag frozen + content_hash | — | Task 2 |
| §5.1 四态状态机 | RuleMeta + Engine 状态过滤 | Task 3/5 |
| §5.2 CI 硬门槛 | loader 一致性 + fixture test | Task 6/7 |
| §5.3 shadow→enforce 晋升 | — Phase 2 | PHASE1-RELEASE 列出 |
| §5.4 Lineage | fact_store 底座;aggregation 延后 | Task 26 + PHASE1-RELEASE |
| §6 引擎 DAG + 懒评估 + 异常隔离 | — | Task 5 |
| §6.5 Shard 流式 + 输出目录 | reader + writer | Task 25/26 |
| §6.6 explain | — | Task 27 |
| §7 new-rule / fixtures --mine | — Phase 2 | PHASE1-RELEASE |
| §8 三层测试 | core/rules/e2e 目录 | Task 7/28 |
| §9 MVP 规则库 | 12 signals + 6 policies | Task 8-24 |
| §9.4 穿刺 neg fixtures | — | Task 12/19/22 fixtures |
| §11 技术栈 | pyproject + deps | Task 0 |

## 附录 B — 与 spec 的偏差(明示)

1. **fixture 下界默认 3+3,非 spec 的 20+20** — 工程可行性取舍,见 Task 7 前言。CI 变量 `RULEFORGE_MIN_POS_FIXTURES`/`MIN_NEG_FIXTURES` 控制,Phase 2 前务必调回 spec 值。
2. **新增 `sig.structure.last_role_is_assistant` signal** — spec §9.1 未列,但 `pol.structure.assistant_missing` 必须依赖它,否则违反"signal 产事实、policy 组合判决"的分层约束。见 Task 10。
3. **新增 `sig.assistant.has_reasoning_leak_prefix` signal** — 同上,spec 只提 `pol.format.reasoning_leaked_into_content`,plan 阶段把判定逻辑规范成 signal+policy 两层。见 Task 24。
4. **`ruleforge/rules/_lib/text.py` 共享 helper** — spec 未显式定义,但 3 条语言 signal 必须复用。plan 阶段引入,下划线前缀表示非规则。
5. **CLI `verify` 不强依赖 pytest** — spec §5.2 的 CI 门槛在本 plan 里由两条腿支撑:pytest 跑全量 fixture(主),`ruleforge verify` 做 loader 一致性(快)。两者互补。



# RuleForge 设计文档

**Date**: 2026-05-12
**Status**: Draft (awaiting review)
**Owner**: lxs

## 1. 项目目标与定位

### 1.1 一句话定义

RuleForge 是一个**可持续演进、可审计、高精度**的 SFT 数据质检引擎,以"**规则铸造厂**"为隐喻:每一条规则从起草(draft)到淬火(shadow 实战验证)到上架(enforce)到退役(deprecated),都留下完整履历。

### 1.2 主职责

Gatekeeper(单一职责):输入 SFT JSONL 样本,输出 `{pass, reject}` 判定与证据。产出是**清洗过的数据集** + **规则命中谱系(lineage)**。

本系统**不**做:
- 运行时大模型判决(成本与稳定性矛盾)。
- 质量度量/可视化面板(未来可在 lineage 数据基础上扩展,非 MVP 职责)。
- 软信号聚合/加权打分(与"无误报"契约冲突)。

### 1.3 核心理念(对应初衷)

| 初衷 | 落地 |
|---|---|
| 规则最小化 | 原子 signal 只做一件事;组合推到 policy 层;严禁 signal 之间互相调用 |
| 不求超准确,求无误报 | 每条 policy 声明误报率上界 `ε`,fixture + LLM 裁判抽样共同把关 precision ≥ 1 − ε |
| 不断叠加、组合、扩展 | policy = signals 的任意 predicate;signals 可被多个 policy 复用;新规则是新文件夹,互不污染 |
| AI 让写规则变容易 | AI 只在两处进回路:`new-rule` 起草、`promote` shadow→enforce 晋升审批;运行时全是纯函数 |
| 持续演进 | 规则四态状态机 + CI 门槛 + lineage JSONL,构成演进的可观测底座 |

## 2. 形式化基础

- **样本** `x ∈ X`:一条 SFT 记录(`version / meta_info / messages / tools?` 结构体)。
- **信号**(Signal):纯函数 `s: X → V_s`,`V_s ∈ {bool, str, float, list, dict}`。仅产出事实,不做判决;不得读其它信号或副作用。
- **事实袋**(Fact Bag) `F(x) = { s_i(x) }`:本次扫描为样本积累的全部 signal 结果,frozen,policy 只读。
- **策略**(Policy):`p: F → Verdict ∪ {⊥}`,`Verdict = { pass, reject(codes, evidences) }`,`⊥` 表示本策略不表态。
- **引擎**:先按 DAG 计算 signals,再遍历所有启用的 policies 聚合 verdict。聚合规则:任一 policy 返回 `reject` → 最终 `reject`(合并所有 reject codes 与 evidences);否则 `pass`。policy 遍历顺序不影响结果。
- **精度合约**:每条 policy 声明 `fpr_bound ε`,并持有 fixture 集 `F_pos, F_neg`。签发条件:
  1. `signal/policy(f) == expected ∀ f ∈ F_pos ∪ F_neg`
  2. shadow→enforce 前,对生产命中集的抽样估计 precision `π̂` 满足 Wilson 95% 置信下界 `π̂_lo ≥ 1 − ε`。
- **规则最小化原则**:新 signal 在已有 signals 的空间上若可用布尔/字符串/数值运算线性表达,应写成 policy 而非新 signal。由 code review 把关,不做自动证明。

## 3. 目录结构

```
ruleforge/
├── ruleforge/                    # 源码包
│   ├── __init__.py
│   ├── cli.py                    # typer CLI: scan / verify / new-rule / fixtures / promote / explain
│   ├── core/
│   │   ├── sample.py             # Sample Pydantic 模型 + 访问器
│   │   ├── verdict.py            # Verdict / Evidence / Reject / SampleResult
│   │   ├── registry.py           # @signal / @policy 装饰器 + 注册表
│   │   ├── engine.py             # Engine(run / run_stream)
│   │   ├── contract.py           # 精度合约校验器(fixture + Wilson CI)
│   │   ├── fact_store.py         # parquet 落盘:facts / verdicts
│   │   └── llm.py                # LLM copilot client(mockable)
│   ├── io/
│   │   ├── reader.py             # jsonl shard 流式读取 + parse 错误隔离
│   │   └── writer.py             # shard 粒度输出 + 断点续跑
│   └── rules/
│       ├── signals/<slug>/       # 每条 signal 独立目录
│       └── policies/<slug>/      # 每条 policy 独立目录
├── fixtures/                     # 跨规则共享的样本银行(慎用)
├── reports/                      # 每次 scan / verify / promote 运行的产物
├── tests/
│   ├── rules/                    # 通用 fixture 加载器(一次性覆盖所有规则)
│   ├── core/                     # 引擎 / registry / fact_store 单测
│   └── e2e/                      # 端到端 smoke(10 条精挑样本)
├── docs/superpowers/specs/
├── pyproject.toml
└── README.md
```

**每条规则文件夹内容**(示例 `ruleforge/rules/signals/lang_user_final_is_zh/`):

```
rule.py                 # signal/policy 实现
meta.yaml               # 元数据(id/kind/status/fpr_bound/depends_on/description/...)
fixtures/
├── pos/                # 应触发
│   ├── 001.json        # 完整 Sample JSON
│   └── 001.reason.md   # 为什么它是正例
└── neg/                # 不应触发(尤其收录"看起来像但不是"的样本)
    ├── 001.json
    └── 001.reason.md
REPORT.md               # 最近一次 verify / promote 生成的精度体检报告
```

## 4. 数据模型

### 4.1 Sample(Pydantic v2)

```python
Role = Literal["system", "user", "assistant", "tool"]

class ToolCall(BaseModel):
    id: str | None = None
    type: str | None = None
    function: dict[str, Any] | None = None

class Message(BaseModel):
    role: Role
    content: str | None = None
    reasoning_content: str | None = None
    weight: int | None = None
    tool_call_id: str | None = None
    tool_calls: list[ToolCall] | None = None
    model_config = {"extra": "allow"}

class MetaInfo(BaseModel):
    teacher: str | None = None
    query_source: str | None = None
    language: str | None = None
    category: str | None = None
    rounds: int | None = None
    unique_info: dict[str, Any] | None = None
    model_config = {"extra": "allow"}

class Sample(BaseModel):
    version: str | None = None
    meta_info: MetaInfo = Field(default_factory=MetaInfo)
    messages: list[Message]
    tools: list[dict[str, Any]] | None = None
    model_config = {"extra": "allow"}

    # 访问器(signal 必须只经由这些接口访问样本)
    def user_messages(self) -> list[Message]: ...
    def assistant_messages(self) -> list[Message]: ...
    def last_assistant(self) -> Message | None: ...
    def last_assistant_content(self) -> str | None: ...
    def last_user_content(self) -> str | None: ...
    def declared_language(self) -> str | None: ...
    def sample_id(self) -> str: ...   # 优先 meta_info.unique_info.data_id;fallback (source_path, line_no)
```

**设计决策**:所有模型开 `extra="allow"`,容忍野生字段,避免上游 schema 微调就把整个 pipeline 打爆。

### 4.2 Verdict / Evidence

```python
class Evidence(BaseModel):
    path: str | None = None       # e.g. "messages[2].content[-5:]"
    excerpt: str | None = None    # ≤ 200 字
    extras: dict[str, Any] = {}

class Reject(BaseModel):
    code: str                     # 稳定短码,e.g. "lang.user_zh_assistant_en"
    evidence: Evidence | None = None

class SampleResult(BaseModel):
    sample_id: str
    verdict: Literal["pass", "reject"]
    reject_codes: list[str] = []
    evidences: list[Evidence] = []
    facts_hash: str
```

### 4.3 FactBag

```python
@dataclass(frozen=True)
class FactBag:
    values: Mapping[str, Any]            # signal_id → value
    signal_versions: Mapping[str, str]   # signal_id → content hash (用于增量复跑判断)
```

## 5. 规则生命周期

### 5.1 四态状态机

```
  draft  ──(fixture+contract 通过)──▶ shadow ──(precision 合约通过)──▶ enforce
    ▲                                    │                               │
    └────────────────(手动降级原因)──────┴───────────(手动降级 | precision 跌破 ε)──┐
                                                                                     ▼
                                                                                deprecated
```

- **draft**:不进主扫描,仅本地 verify。
- **shadow**:主扫描跑、写 facts、但**不采纳 verdict**。
- **enforce**:verdict 生效。
- **deprecated**:不再运行,历史命中记录保留,文件夹保留。`meta.yaml` 必填 `deprecated_reason`。

### 5.2 CI 硬门槛

| 检查 | 失败后 |
|---|---|
| 每条规则 fixture 100% 通过 | block |
| signal ≥ 20 正 + 20 负;policy ≥ 10 正 + 10 负 | block |
| meta.yaml 必填字段齐全 | block |
| policy `depends_on` 指向的 signal 存在且非 deprecated | block |
| id 全局唯一 | block |
| 状态跃迁合法(只允许 draft→shadow→enforce→deprecated;反向需 `downgrade_reason`) | block |
| engine 端到端 smoke 通过 | block |
| 孤儿 signal(无任何 policy 引用) | warn |

### 5.3 shadow→enforce 晋升流程

`ruleforge promote <rule_id>` 执行:
1. 在最近一次全量/抽样扫描的 facts.parquet 中,筛出 `rule_id` 的命中集(≥ 100 条为进入审批的必要条件)。
2. 从命中集随机抽 `M`(默认 30)条,送固定 prompt 的 LLM 裁判,产出 `{correct_reject, false_positive, uncertain}` 判定与理由。
3. 作者人工复核 LLM 标为 `uncertain` 的样本(最多 10 条),其余按 LLM 结果计 precision 估计 `π̂`。
4. 计算 Wilson 95% 置信区间;若下界 `π̂_lo ≥ 1 − ε` 则通过。
5. 生成 `REPORT.md`(含 LLM 判决、作者复核、π̂、置信区间);作者改 `meta.yaml` 的 `status: enforce` 并提 PR。

### 5.4 Lineage(运行履历)

每次 `scan / verify / promote` 向 `reports/lineage.jsonl` 追加:

```jsonl
{"ts":"2026-05-12T09:30","run_id":"r_abc","rule_id":"sig.assistant.surrounding_ws","event":"scan","status":"shadow","hits":12480,"samples":200000,"precision":null,"fixture_pass":true}
{"ts":"2026-05-13T11:15","run_id":"r_def","rule_id":"sig.assistant.surrounding_ws","event":"promote","status":"enforce","precision":0.998,"ci_lo":0.987,"ci_hi":1.0}
```

`grep rule_id` 即可查任一规则的全部生命事件。

## 6. 执行引擎

### 6.1 单样本处理流程

```
Sample x
  └─▶ Signal DAG(拓扑排序,懒评估:只跑被本次启用 policies 引用的 signal)
        └─▶ FactBag F(x)  [frozen]
              └─▶ Policies(按注册顺序遍历)
                    └─▶ 聚合:任一 reject → Reject(合并所有 codes/evidences);否则 pass
                          └─▶ SampleResult
```

### 6.2 引擎接口

```python
class Engine:
    def __init__(self, mode: Literal["enforce_only", "shadow_inclusive"] = "enforce_only"): ...
    def run(self, sample: Sample) -> SampleResult: ...
    def run_stream(self, samples: Iterable[Sample]) -> Iterable[SampleResult]: ...
```

- `enforce_only`:生产扫描。shadow 规则仍跑(写 facts)但不影响 verdict。
- `shadow_inclusive`:dry-run / CI 用,shadow 规则参与 verdict。

### 6.3 懒评估

Engine 启动时,对启用的 policies 做依赖闭包,只加载闭包里的 signals。孤儿 signal 不执行。

### 6.4 异常隔离

单条样本在 signal/policy 内抛异常,**不**中断扫描。样本写入 `errors/*.jsonl`(含 sample_id、rule_id、traceback),原样本保留在未分流状态(既不 passed 也不 rejected)。作者可用 `ruleforge explain <sample_id>` 复现。

### 6.5 Shard 流式扫描

```
ruleforge scan <input_dir> --out <output_dir> --workers 8 [--status shadow,enforce] [--dry-run]
```

- 多进程按 shard 分片,每 shard 处理完写 `done.txt` 断点标记。
- 输出目录:
  ```
  reports/run_<run_id>/
  ├── verdicts.parquet          # per-sample:sample_id, verdict, reject_codes, facts_hash
  ├── facts.parquet             # per-hit:sample_id, signal_id, value, signal_version
  ├── hit_counts.json           # per-rule:命中数 / 总样本数
  ├── passed/*.jsonl            # dry-run 不写
  ├── rejected/*.jsonl          # 附 reject_codes、evidences
  └── errors/*.jsonl
  ```

### 6.6 调试入口

`ruleforge explain <sample_id>`:单样本重跑,输出逐 signal / policy 的值与 evidence,给人看。

`ruleforge scan --dry-run`:不写 passed/rejected 样本,只产出 reports + 命中计数,用来快速评估"若现在执行会拒多少"。

## 7. 规则创作工作流(人 × AI copilot)

### 7.1 LLM 仅在两处进回路

1. **`ruleforge new-rule`**:起草 rule.py / meta.yaml / fixtures 初稿。
2. **`ruleforge promote`**:shadow→enforce 时对命中集抽样做 precision 裁判。

其它所有阶段(扫描、verify、explain)**不调 LLM**。

### 7.2 `new-rule` 流程

AI 的产物是**起草初稿**(代码 + 元数据 + 各 1 条 seed fixture),不是完整的 fixture 集。补 fixture 到 CI 门槛(signal ≥20 正/负、policy ≥10 正/负)是下一步 `fixtures --mine` 的职责。

```
ruleforge new-rule --kind signal --intent "assistant 最终回复首尾有多余空白" --seed samples/bad-1.json
  ├─ prompt 上下文 = intent + seed samples + 同类规则代码(few-shot) + Sample schema 文档
  ├─ AI 产出 bundle:rule.py / meta.yaml / fixtures/pos/001.json / fixtures/neg/001.json
  ├─ 静态 AST 校验:
  │    ├─ 仅写 rules/<slug>/ 下的文件
  │    ├─ import 白名单:re / unicodedata / typing / ruleforge.core.*
  │    ├─ signal 不调用其它 signal / policy(只能通过 depends_on)
  │    └─ meta.yaml schema 校验
  ├─ 不合规 → 打回让 AI 重试,最多 3 轮
  └─ 3 轮仍不合规 → 把最后一轮草稿交给作者手工修
```

### 7.3 `fixtures --mine` 加速 fixture 凑数据

```
ruleforge fixtures --mine sig.xxx
  ├─ 从最近一次 facts.parquet 抽:
  │    ├─ signal 命中者 N 条
  │    └─ signal 未命中但"相似"的 M 条(按 category/language/length bucket 对齐)
  ├─ 固定 prompt 让 LLM 给每条打 pos/neg/uncertain + 一句 reason
  └─ 作者在终端一屏一条按 y/n/u 确认;y/n 入 fixture,u 丢弃
```

目标:把"凑 40 条 fixture"从 30 分钟压到 5 分钟,作者做审题,不从零标。

### 7.4 作者黄金路径

1. 发现坏例(翻 rejected/ 或手上已有)。
2. `ruleforge new-rule ...` 起草。
3. `ruleforge fixtures --mine ...` 补 fixture。
4. `ruleforge verify <rule_id>` 本地 fixture 体检。
5. PR → CI 跑全量 verify → 合入(状态 draft 或 shadow)。
6. 累计 ≥100 命中后 `ruleforge promote <rule_id>` → 精度合约过 → PR 升 enforce。

## 8. 测试策略

三层,对应精度合约。

### L1 — 规则 fixture(精度合约的 CI 落地)

- 位置:`ruleforge/rules/**/fixtures/`
- 加载器:`tests/rules/test_all_fixtures.py` 自动遍历所有规则,对 `pos/*.json` 断言触发、`neg/*.json` 断言不触发。
- 作者加新规则**不**改测试代码。
- 加速选项:
  - `pytest tests/rules/ --rule <id>`:只跑指定规则的 fixture。
  - `pytest tests/rules/ --changed-since main`:只跑本 PR 改过的规则 + 依赖闭包。

### L2 — 核心单测

- 位置:`tests/core/`
- 覆盖:DAG 拓扑、优先级聚合、懒评估、shadow/enforce 模式切换、异常隔离、fact_store 读写、sample 访问器。

### L3 — 端到端 smoke

- 位置:`tests/e2e/`
- 数据:`tests/e2e/fixtures/smoke.jsonl`(10 条精挑样本,覆盖多角色、带 tool_calls、多语言、中英混杂)。
- 断言:`ruleforge scan` stdout 摘要 + 输出目录结构 + `verdicts.parquet` 关键列。

## 9. MVP 规则库

### 9.1 Signals(原子事实)

| ID | 类别 | 返回值 | 说明 |
|---|---|---|---|
| `sig.lang.user_final_is_zh` | 语言 | bool | 最后一条 user message 的自然语言文本(扣掉 code block/inline code)以中文为主 |
| `sig.lang.assistant_final_is_en` | 语言 | bool | 最后一条 assistant `content` 的自然语言文本以英文为主 |
| `sig.lang.assistant_final_is_zh` | 语言 | bool | 同上,中文 |
| `sig.lang.declared` | 语言 | str\|None | `meta_info.language` 原样 |
| `sig.assistant.content_empty` | 结构 | bool | 最后一条 assistant `content` 是 None 或 strip 后为空 |
| `sig.assistant.surrounding_ws` | 结构 | bool | 最后一条 assistant `content` 首/尾有多余空白 |
| `sig.assistant.has_code_looking_blocks` | 代码 | list[span] | 启发式识别"看起来像代码"的段落(见 9.3) |
| `sig.assistant.code_outside_fence` | 代码 | bool | 存在 code-looking span 未被三反引号包裹 |
| `sig.user.asked_no_fence` | 上下文 | bool | user 显式要求"别用 markdown / 不要代码块 / 纯文本" |
| `sig.user.asked_english_reply` | 上下文 | bool | user 显式要求英文回答 |

### 9.2 Policies(组合 → reject)

| ID | 表达式 | ε | 初始状态 |
|---|---|---|---|
| `pol.lang.zh_user_en_assistant` | `user_final_is_zh and assistant_final_is_en and not asked_english_reply` | 0.01 | shadow |
| `pol.format.empty_assistant` | `assistant.content_empty` | 0.0 | shadow |
| `pol.format.surrounding_ws` | `assistant.surrounding_ws` | 0.0 | shadow |
| `pol.format.code_outside_fence` | `assistant.code_outside_fence and not user.asked_no_fence` | 0.05 | shadow |
| `pol.format.reasoning_leaked_into_content` | assistant.content 以典型思考痕迹开头("Let me think..." / "我需要先分析...") | 0.02 | shadow |
| `pol.structure.assistant_missing` | 对话最后一条非 assistant 或 messages 为空 | 0.0 | shadow |

### 9.3 关键 signal 的实现细节

**`sig.lang.user_final_is_zh`**:

```python
def _strip_code(text: str) -> str:
    text = re.sub(r"```.*?```", " ", text, flags=re.S)
    text = re.sub(r"`[^`\n]+`", " ", text)
    text = re.sub(r"^\s*(\$|>>>|#) .*$", " ", text, flags=re.M)
    return text

def _is_mostly_zh(text: str, min_ratio: float = 0.3, min_chars: int = 10) -> bool:
    cleaned = _strip_code(text)
    # CJK Unified Ideographs: U+4E00–U+9FFF
    han = sum(1 for c in cleaned if "一" <= c <= "鿿")
    letters = sum(1 for c in cleaned if c.isalpha())
    if han + letters < min_chars:
        return False
    return han / max(han + letters, 1) >= min_ratio
```

阈值参数通过 meta.yaml 暴露,fixture 反向驱动调整。

**`sig.assistant.has_code_looking_blocks`**:正则组合,连续 ≥3 行命中或总占比 ≥40% 视为代码段。`fpr_bound: 0.15`——signal 层刻意放宽召回,决策推到 policy。

**`sig.assistant.code_outside_fence`**:先取 `has_code_looking_blocks` 的 spans,再用 fence 区间集合做差集,任一 span 不在 fence 内即 True。

**`sig.user.asked_no_fence`**:正则白名单(见第 9.3 节代码段,中英文皆覆盖)。

### 9.4 穿刺测试(fixtures/neg 必收)

以下 5 类"看似坏但不该被拒"的样本,必须进对应 policy 的 `fixtures/neg/`,每条附 `reason.md`:

1. 合法的中英混杂技术问答(中文问,中文答但引用英文 API 名 / log 片段)——不该被 `pol.lang.*` 拒。
2. user 明确要求英文回复——不该被 `pol.lang.*` 拒。
3. 代码块内的英文 traceback,fence 外是中文解释——不该被 `pol.format.code_outside_fence` 拒。
4. user 要求"别用 markdown",assistant 用纯文本答含代码片段——不该被 `pol.format.code_outside_fence` 拒。
5. `content` 以 "So," / "首先," 开头——是正常话头,不是 reasoning 泄漏——不该被 `pol.format.reasoning_leaked_into_content` 拒。

### 9.5 规则风格谱系覆盖

| 风格 | MVP 覆盖 |
|---|---|
| 字符级 | ✅ `sig.assistant.surrounding_ws` |
| 结构级 | ✅ `pol.structure.assistant_missing` |
| 词法/正则级 | ✅ `sig.user.asked_no_fence` |
| 启发式/语言识别 | ✅ `sig.lang.*` |
| 上下文条件型(前提+断言) | ✅ `pol.format.code_outside_fence` |
| 跨字段一致性 | ✅ `pol.lang.zh_user_en_assistant` |

6 种风格全部通过,证明架构对未来扩展敞开。

## 10. 非目标与未来延伸

### 10.1 MVP 非目标

- 分布式/集群运行(Spark/Ray)——只做单机 shard 流式。
- 质量度量/仪表盘——不做。
- 规则自动挖掘(AI 从数据里主动提规则)——第二阶段。
- DSL 化 policy 表达——policy 现直写 Python,DSL 在有需求时再加。
- Patch / fix / flag 动作——只做 pass/reject 两态。

### 10.2 架构已留好的扩展位

- **rule mining**(AI 挖规则):facts.parquet 即现成特征矩阵。
- **policy DSL**:policy 目前是 Python 函数,未来可增加"DSL → Python 编译"的前端,不影响引擎。
- **多 action**:verdict enum 可扩展(Reject → Reject | Fix | Flag),引擎已经把"声明意图"与"执行副作用"分离,加新 action 是局部改动。
- **分布式**:`run_stream` 是流式,套 Ray/Spark 时只需替换 shard 调度层。

## 11. 技术栈

- Python 3.11+
- CLI: Typer
- 数据模型: Pydantic v2(`extra="allow"`)
- 数据存储: SQLite(lineage 查询) + Parquet(facts/verdicts)
- 测试: pytest
- 规则库加载: 递归 import `ruleforge.rules`,装饰器自注册
- LLM 客户端: 受控 client,支持 mock(单元测试时 deterministic fixture)

## 12. 开放问题 / 待后续讨论

- `sig.user.asked_no_fence` 的正则白名单覆盖度——MVP 先收已知模式,shadow 运行后按 false negatives 补。
- `pol.format.reasoning_leaked_into_content` 的起手短语清单——高误伤风险,shadow 期仔细审。
- LLM 裁判 prompt 版本管理——初版放 `ruleforge/core/llm_prompts/` 下,显式版本号,避免 prompt 漂移影响 precision 估计可比性。
- facts.parquet 的压缩与保留策略——38GB 输入会产生较大 facts 表,需要保留窗口或分级压缩,MVP 先不优化,上线后看实际大小。

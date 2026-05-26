"""One-shot generator for smoke.jsonl. Run from repo root:

    python tests/e2e/fixtures/_build_smoke.py

Kept under fixtures/ so the recipe lives next to its output.
"""

from __future__ import annotations

import json
from pathlib import Path


def sample(data_id: str, messages, *, language=None) -> dict:
    meta = {"unique_info": {"data_id": data_id}}
    if language is not None:
        meta["language"] = language
    return {
        "version": "v1",
        "meta_info": meta,
        "messages": messages,
    }


SAMPLES = [
    # 01 — clean zh conversation, pass
    sample(
        "smoke_01",
        [
            {"role": "user", "content": "请简要介绍一下勾股定理的内容和应用场景。"},
            {
                "role": "assistant",
                "content": "勾股定理指出,在直角三角形中,两条直角边的平方之和等于斜边的平方。它广泛用于几何测量、工程设计与导航。",
            },
        ],
        language="zh",
    ),
    # 02 — clean en conversation, pass
    sample(
        "smoke_02",
        [
            {
                "role": "user",
                "content": "Could you briefly explain the Pythagorean theorem and where it is useful?",
            },
            {
                "role": "assistant",
                "content": "The Pythagorean theorem states that in a right triangle the square of the hypotenuse equals the sum of the squares of the other two sides. It is commonly used in geometry, navigation and engineering measurements.",
            },
        ],
        language="en",
    ),
    # 03 — zh user, en assistant, no explicit english request → reject (lang mismatch)
    sample(
        "smoke_03",
        [
            {"role": "user", "content": "请简单介绍一下勾股定理是什么,以及它的典型应用。"},
            {
                "role": "assistant",
                "content": "The Pythagorean theorem says that in a right triangle the square of the hypotenuse equals the sum of the squares of the two legs. It is widely used in geometry, navigation and engineering.",
            },
        ],
        language="zh",
    ),
    # 04 — zh user, en assistant, but user explicitly asks for english → pass
    sample(
        "smoke_04",
        [
            {
                "role": "user",
                "content": "请用英文回答:简单介绍一下勾股定理,以及它最常见的应用场景。",
            },
            {
                "role": "assistant",
                "content": "Sure. The Pythagorean theorem states that for a right triangle the square of the hypotenuse equals the sum of the squares of the two legs. It is used in geometry, navigation and engineering work.",
            },
        ],
        language="zh",
    ),
    # 05 — assistant content has trailing newlines / whitespace → reject (surrounding_ws)
    sample(
        "smoke_05",
        [
            {"role": "user", "content": "Hi there, can you greet me back briefly?"},
            {
                "role": "assistant",
                "content": "\n\nHello! Nice to meet you, hope your day is going well so far.\n\n",
            },
        ],
        language="en",
    ),
    # 06 — assistant content empty string → reject (empty_assistant)
    sample(
        "smoke_06",
        [
            {"role": "user", "content": "Please share one short fun fact about octopuses."},
            {"role": "assistant", "content": ""},
        ],
        language="en",
    ),
    # 07 — assistant has bare code (no fences), user didn't ask for no-markdown → reject
    sample(
        "smoke_07",
        [
            {
                "role": "user",
                "content": "Show me a tiny Python function that adds two numbers, please.",
            },
            {
                "role": "assistant",
                "content": (
                    "Sure, here is a small example:\n"
                    "def add(a, b):\n"
                    "    return a + b\n"
                    "result = add(2, 3)\n"
                    "print(result)\n"
                    "# prints 5\n"
                ),
            },
        ],
        language="en",
    ),
    # 08 — assistant has bare code BUT user asked for no markdown → pass
    sample(
        "smoke_08",
        [
            {
                "role": "user",
                "content": "No markdown please, plain text only. Just show a tiny Python add function.",
            },
            {
                "role": "assistant",
                "content": (
                    "Sure, plain text as requested:\n"
                    "def add(a, b):\n"
                    "    return a + b\n"
                    "result = add(2, 3)\n"
                    "print(result)\n"
                    "# prints 5"
                ),
            },
        ],
        language="en",
    ),
    # 09 — conversation ends with user (no trailing assistant) → reject (assistant_missing)
    sample(
        "smoke_09",
        [
            {"role": "user", "content": "What's a good way to learn linear algebra?"},
            {
                "role": "assistant",
                "content": "A solid plan is to combine a textbook like Strang's with practice problems and short video lectures.",
            },
            {"role": "user", "content": "Cool, any specific book chapter order you suggest?"},
        ],
        language="en",
    ),
    # 10 — assistant starts with reasoning-leak prefix → reject (reasoning_leaked)
    sample(
        "smoke_10",
        [
            {"role": "user", "content": "How many vowels are in the word strawberry?"},
            {
                "role": "assistant",
                "content": "Let me think step by step about which letters in the word strawberry are vowels and then count them carefully.",
            },
        ],
        language="en",
    ),
]


def main() -> None:
    out = Path(__file__).parent / "smoke.jsonl"
    with out.open("w", encoding="utf-8") as fh:
        for s in SAMPLES:
            fh.write(json.dumps(s, ensure_ascii=False) + "\n")
    print(f"wrote {len(SAMPLES)} samples to {out}")


if __name__ == "__main__":
    main()

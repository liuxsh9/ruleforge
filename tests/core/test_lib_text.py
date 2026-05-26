from ruleforge.rules._lib.text import (
    is_mostly_en,
    is_mostly_zh,
    strip_code_blocks,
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
    text = (
        "回答如下:\n```python\nfor i in range(10):\n    print(i)\n```\n"
        "以上代码做了循环。"
    )
    assert is_mostly_zh(text)


def test_is_mostly_en_false_below_min_chars():
    assert not is_mostly_en("Hi!")


def test_is_mostly_zh_empty():
    assert not is_mostly_zh("")
    assert not is_mostly_en("")

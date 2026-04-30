"""Markdown → IRBlock parser tests."""

from __future__ import annotations

from doc2md.engines.markdown_parser import parse_markdown_to_blocks


def test_heading_levels() -> None:
    blocks = parse_markdown_to_blocks("# H1\n\n## H2\n\n### H3")
    assert [b.type for b in blocks] == ["heading"] * 3
    assert [b.level for b in blocks] == [1, 2, 3]
    assert [b.content for b in blocks] == ["H1", "H2", "H3"]


def test_paragraph_then_heading() -> None:
    blocks = parse_markdown_to_blocks("hello world\n\n# Title")
    assert blocks[0].type == "paragraph"
    assert blocks[0].content == "hello world"
    assert blocks[1].type == "heading"


def test_fenced_code() -> None:
    md = "```python\nprint(1)\n```"
    blocks = parse_markdown_to_blocks(md)
    assert len(blocks) == 1
    assert blocks[0].type == "code"
    assert blocks[0].content == "print(1)"
    assert blocks[0].metadata["lang"] == "python"


def test_pipe_table() -> None:
    md = "| a | b |\n|---|---|\n| 1 | 2 |"
    blocks = parse_markdown_to_blocks(md)
    assert len(blocks) == 1
    assert blocks[0].type == "table"


def test_blockquote() -> None:
    blocks = parse_markdown_to_blocks("> quoted line\n> still quoted")
    assert len(blocks) == 1
    assert blocks[0].type == "quote"
    assert "quoted line" in blocks[0].content


def test_unordered_list() -> None:
    blocks = parse_markdown_to_blocks("- one\n- two\n- three")
    assert len(blocks) == 1
    assert blocks[0].type == "list"


def test_equation_block() -> None:
    md = "$$\nE = mc^2\n$$"
    blocks = parse_markdown_to_blocks(md)
    assert len(blocks) == 1
    assert blocks[0].type == "equation"
    assert "E = mc^2" in blocks[0].content


def test_mixed_document() -> None:
    md = "# Title\n\nSome para.\n\n## Sub\n\n- item 1\n- item 2"
    blocks = parse_markdown_to_blocks(md)
    types = [b.type for b in blocks]
    assert types == ["heading", "paragraph", "heading", "list"]


def test_empty_input() -> None:
    assert parse_markdown_to_blocks("") == []
    assert parse_markdown_to_blocks("\n\n   \n") == []

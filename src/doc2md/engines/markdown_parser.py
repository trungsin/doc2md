"""Lightweight markdown → IRBlock parser.

We don't need a full CommonMark implementation — adapters emit
markdown-flavored output and we walk it block-by-block. Keeps deps zero
(no `mistune`/`markdown-it-py` dependency for the core code path).

Recognized blocks: ATX headings, fenced code, tables (pipe-style),
blockquotes, lists, paragraphs. Equations: `$$...$$` blocks become
`equation` blocks; inline `$...$` stays inside paragraphs.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Iterator

from doc2md.core.ir import IRBlock

_LinePredicate = Callable[[str], bool]

_HEADING_RE = re.compile(r"^(#{1,6})\s+(.*?)\s*#*$")
_FENCE_RE = re.compile(r"^```(\S*)\s*$")
_TABLE_SEP_RE = re.compile(r"^\s*\|?\s*:?-+:?\s*(\|\s*:?-+:?\s*)+\|?\s*$")
_LIST_ITEM_RE = re.compile(r"^\s*([-*+]|\d+\.)\s+")
_BLOCKQUOTE_RE = re.compile(r"^>\s?")
_EQUATION_FENCE_RE = re.compile(r"^\s*\$\$\s*$")


def parse_markdown_to_blocks(markdown: str) -> list[IRBlock]:
    """Walk markdown text → list of IRBlocks. Stable, deterministic."""
    return list(_iter_blocks(markdown.splitlines()))


def _iter_blocks(lines: list[str]) -> Iterator[IRBlock]:
    i = 0
    n = len(lines)
    while i < n:
        line = lines[i]

        if not line.strip():
            i += 1
            continue

        if heading := _HEADING_RE.match(line):
            level = len(heading.group(1))
            yield IRBlock(type="heading", content=heading.group(2).strip(), level=level)
            i += 1
            continue

        if fence := _FENCE_RE.match(line):
            lang = fence.group(1) or ""
            body, i = _consume_until(lines, i + 1, lambda raw: _FENCE_RE.match(raw) is not None)
            yield IRBlock(type="code", content="\n".join(body), metadata={"lang": lang})
            i += 1
            continue

        if _EQUATION_FENCE_RE.match(line):
            body, i = _consume_until(
                lines, i + 1, lambda raw: _EQUATION_FENCE_RE.match(raw) is not None
            )
            yield IRBlock(type="equation", content="\n".join(body))
            i += 1
            continue

        if _BLOCKQUOTE_RE.match(line):
            body, i = _consume_while(lines, i, lambda raw: bool(_BLOCKQUOTE_RE.match(raw)))
            stripped = "\n".join(_BLOCKQUOTE_RE.sub("", b) for b in body)
            yield IRBlock(type="quote", content=stripped)
            continue

        if _LIST_ITEM_RE.match(line):
            body, i = _consume_while(
                lines,
                i,
                lambda raw: bool(_LIST_ITEM_RE.match(raw)) or raw.startswith((" ", "\t")),
            )
            yield IRBlock(type="list", content="\n".join(body))
            continue

        if _looks_like_table(lines, i):
            body, i = _consume_while(lines, i, lambda raw: "|" in raw and raw.strip() != "")
            yield IRBlock(type="table", content="\n".join(body))
            continue

        body, i = _consume_while(lines, i, lambda raw: raw.strip() != "")
        yield IRBlock(type="paragraph", content="\n".join(body))


def _consume_while(
    lines: list[str], start: int, predicate: _LinePredicate
) -> tuple[list[str], int]:
    out: list[str] = []
    i = start
    n = len(lines)
    while i < n and predicate(lines[i]):
        out.append(lines[i])
        i += 1
    return out, i


def _consume_until(
    lines: list[str], start: int, predicate: _LinePredicate
) -> tuple[list[str], int]:
    out: list[str] = []
    i = start
    n = len(lines)
    while i < n and not predicate(lines[i]):
        out.append(lines[i])
        i += 1
    return out, i


def _looks_like_table(lines: list[str], i: int) -> bool:
    """Pipe table = header line containing `|` followed by separator row."""
    if i + 1 >= len(lines):
        return False
    head = lines[i]
    sep = lines[i + 1]
    return "|" in head and bool(_TABLE_SEP_RE.match(sep))

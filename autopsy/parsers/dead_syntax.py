"""PHP syntax that modern PHP refuses to compile: part of the cause of death.

Today this is the curly-brace offset, ``$str{0}``, deprecated in PHP 7.4 and removed in 8.0.
A file containing it is a compile-time fatal error on PHP 8, so the whole page dies before
running a single line. Tree-sitter's current grammar has no node for it, so this scans the
raw text, with strings, comments, heredocs and inline HTML blanked out first.
"""
from __future__ import annotations

import re

DEAD_SYNTAX = [
    ("{} string offsets",
     # $var{...}, $obj->prop{...}, $arr['k']{...}: a variable chain directly followed by "{".
     re.compile(r"\$[A-Za-z_]\w*(?:(?:->|::)\$?[A-Za-z_]\w*|\[[^\[\]\n]*\])*\{"),
     "curly-brace offset access removed in PHP 8.0 (use [])"),
]

_OPEN_TAG = re.compile(r"<\?(?:php\b|=)?", re.I)
_HEREDOC = re.compile(r"<<<[ \t]*([\"']?)([A-Za-z_]\w*)\1\r?\n")


def _blank(chars: list[str], start: int, end: int) -> None:
    for i in range(start, min(end, len(chars))):
        if chars[i] != "\n":
            chars[i] = " "


def mask_non_code(text: str) -> str:
    """Return `text` with everything that isn't PHP code replaced by spaces (newlines kept)."""
    chars = list(text)
    n = len(text)
    i = 0
    in_php = False
    while i < n:
        if not in_php:
            match = _OPEN_TAG.search(text, i)
            end = match.start() if match else n
            _blank(chars, i, end)
            if not match:
                break
            i = match.end()
            in_php = True
            continue
        c = text[i]
        two = text[i:i + 2]
        if two == "?>":
            in_php = False
            i += 2
        elif c in "'\"":
            j = i + 1
            while j < n and text[j] != c:
                j += 2 if text[j] == "\\" else 1
            _blank(chars, i, j + 1)
            i = j + 1
        elif two == "//" or c == "#":
            j = i
            while j < n and text[j] != "\n" and text[j:j + 2] != "?>":
                j += 1
            _blank(chars, i, j)
            i = j
        elif two == "/*":
            j = text.find("*/", i + 2)
            j = n if j == -1 else j + 2
            _blank(chars, i, j)
            i = j
        elif text.startswith("<<<", i) and (heredoc := _HEREDOC.match(text, i)):
            closer = re.compile(r"^[ \t]*" + re.escape(heredoc.group(2)) + r"\b", re.M)
            found = closer.search(text, heredoc.end())
            j = found.end() if found else n
            _blank(chars, i, j)
            i = j
        else:
            i += 1
    return "".join(chars)


def _snippet(text: str, start: int) -> str:
    """The offending expression up to its closing brace, trimmed for display."""
    depth = 0
    for j in range(start, min(len(text), start + 60)):
        if text[j] == "{":
            depth += 1
        elif text[j] == "}":
            depth -= 1
            if depth == 0:
                return text[start:j + 1]
        elif text[j] == "\n":
            break
    return text[start:start + 40].split("\n")[0]


def find_dead_syntax(text: str) -> list[dict]:
    """Return [{"syntax", "why", "line", "text"}] for every removed construct in PHP `text`."""
    text = text or ""
    code = mask_non_code(text)
    found = []
    for name, pattern, why in DEAD_SYNTAX:
        for match in pattern.finditer(code):
            found.append({
                "syntax": name,
                "why": why,
                "line": text.count("\n", 0, match.start()) + 1,
                "text": _snippet(text, match.start()),
            })
    return sorted(found, key=lambda f: (f["line"], f["syntax"]))

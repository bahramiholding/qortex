from __future__ import annotations

ESC = "\\"


def like_pattern(term: str) -> str:
    t = (term or "").strip().replace(ESC, ESC + ESC).replace("%", ESC + "%").replace("_", ESC + "_")
    return f"%{t}%"

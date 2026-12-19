from __future__ import annotations

import contextvars
import json
import re
from pathlib import Path
from typing import Any

_LANG: contextvars.ContextVar[str] = contextvars.ContextVar("qortex_lang", default="fa")

_FA_RE = re.compile(r"[؀-ۿ]")
_DIGITS = {**{c: str(i) for i, c in enumerate("۰۱۲۳۴۵۶۷۸۹")}, **{c: str(i) for i, c in enumerate("٠١٢٣٤٥٦٧٨٩")},
           "٫": ".", "٬": ",", "٪": "%", "،": ",", "؛": ";", "؟": "?", "−": "-"}
_DIGIT_RE = re.compile("[" + "".join(_DIGITS) + "]")
_NUM_RE = re.compile(r"[-+−]?[0-9۰-۹٠-٩](?:[0-9۰-۹٠-٩.,٫٬/:]*[0-9۰-۹٠-٩])?")
_QUOTE_RE = re.compile(r"«([^«»]*)»")
_TRAIL_RE = re.compile(r"^(.*?)([\s.:؛،!؟?…]+)$", re.S)
_SPLIT_RE = re.compile(r"(\s+[·—–|]\s+|\s*[:،؛]\s+|\s*[()]\s*|\s+/\s+|\s*\n\s*)")
_PH_RE = re.compile(r"\{([nq])\}")
_END_RE = re.compile(r"[\s.:;,!?؛،؟…]+$")
_WILD_GROUP = r"([^·—–|؛\n]+?)"
_LEAD_RE = re.compile(r"^([•▪◦●*✓✗·—–]+\s*)(.+)$", re.S)


def has_fa(s: str) -> bool:
    return bool(_FA_RE.search(s))


def latinize(s: str) -> str:
    return _DIGIT_RE.sub(lambda m: _DIGITS[m.group(0)], s)


def norm_key(s: str) -> str:
    s = s.replace("ي", "ی").replace("ك", "ک").replace(" ", " ")
    return re.sub(r"[ \t]+", " ", s).strip()


class Catalog:
    def __init__(self, *dicts: dict[str, str]) -> None:
        self.exact: dict[str, str] = {}
        self.templates: dict[str, str] = {}
        wild: dict[str, str] = {}
        for d in dicts:
            for k, v in d.items():
                if not v:
                    continue
                nk = norm_key(k)
                if "{s}" in nk:
                    if len([w for w in nk.replace("{s}", " ").split() if has_fa(w)]) >= 2:
                        wild[nk] = v
                    continue
                (self.templates if _PH_RE.search(nk) else self.exact)[nk] = v
        for table in (self.exact, self.templates):
            for k, v in list(table.items()):
                bk = _END_RE.sub("", k)
                if bk != k and bk and has_fa(bk) and bk not in table:
                    table[bk] = _END_RE.sub("", v)
        derived: dict[str, str] = {}
        for k, v in sorted(self.templates.items()):
            if len([w for w in _PH_RE.sub(" ", k).split() if has_fa(w)]) < 2:
                continue
            dk, dv = _positional(k, v)
            if dk not in wild:
                derived.setdefault(dk, dv)
        self.wild: list[tuple[str, re.Pattern[str], str]] = [
            (max(k.split("{s}"), key=len), re.compile(_WILD_GROUP.join(re.escape(x) for x in k.split("{s}")), re.S), v)
            for table in (wild, derived)
            for k, v in sorted(table.items(), key=lambda kv: (-len(kv[0]), kv[0]))]


def _positional(k: str, v: str) -> tuple[str, str]:
    kinds = [m.group(1) for m in _PH_RE.finditer(k)]
    pos = {"n": [i + 1 for i, x in enumerate(kinds) if x == "n"], "q": [i + 1 for i, x in enumerate(kinds) if x == "q"]}
    def rep(m: re.Match) -> str:
        lst = pos[m.group(1)]
        if not lst:
            return ""
        i = lst.pop(0)
        return "“{%d}”" % i if m.group(1) == "q" else "{%d}" % i
    return _PH_RE.sub("{s}", k), _PH_RE.sub(rep, v)


def _fill(tpl: str, args: list[tuple[str, str]]) -> str:
    out = re.sub(r"\{(\d)\}", lambda m: args[int(m.group(1)) - 1][1] if int(m.group(1)) - 1 < len(args) else "", tpl)
    queue = {"n": [a[1] for a in args if a[0] == "n"], "q": [a[1] for a in args if a[0] == "q"]}
    return _PH_RE.sub(lambda m: queue[m.group(1)].pop(0) if queue[m.group(1)] else "", out)


def _lookup(cat: Catalog, s: str, depth: int) -> str | None:
    out = _lookup_tpl(cat, s, depth)
    if out is not None or depth >= 3:
        return out
    for frag, rx, v in cat.wild:
        if frag not in s:
            continue
        m = rx.fullmatch(s)
        if m:
            vals = [translate_with(cat, g, depth + 1) for g in m.groups()]
            out = re.sub(r"\{(\d)\}", lambda x: vals[int(x.group(1)) - 1] if int(x.group(1)) <= len(vals) else "", v)
            seq = iter(vals)
            return re.sub(r"\{s\}", lambda _m: next(seq, ""), out)
    return None


def _lookup_tpl(cat: Catalog, s: str, depth: int) -> str | None:
    hit = cat.exact.get(s)
    if hit is not None:
        return hit
    if not cat.templates:
        return None
    qs: list[str] = []

    def _q(m: re.Match) -> str:
        inner = m.group(1)
        qs.append("“" + (translate_with(cat, inner, depth + 1) if depth < 3 else inner) + "”")
        return "«{q}»"

    key = _QUOTE_RE.sub(_q, s)
    if not qs and not _NUM_RE.search(s):
        return None
    nums: list[str] = []

    def _n(m: re.Match) -> str:
        nums.append(latinize(m.group(0)))
        return "{n}"

    key = _NUM_RE.sub(_n, key)
    ordered: list[tuple[str, str]] = []
    qi = ni = 0
    for m in _PH_RE.finditer(key):
        if m.group(1) == "q":
            ordered.append(("q", qs[qi])); qi += 1
        else:
            ordered.append(("n", nums[ni])); ni += 1
    tpl = cat.templates.get(key)
    return _fill(tpl, ordered) if tpl is not None else None


def translate_with(cat: Catalog, text: str, depth: int = 0) -> str:
    if not text or not has_fa(text):
        return text
    if not has_fa(latinize(text)):
        return latinize(text)
    lead = re.match(r"^\s*", text).group(0)
    trail = re.search(r"\s*$", text).group(0)
    s = norm_key(text)
    if not s:
        return text
    out = _lookup(cat, s, depth)
    lm = _LEAD_RE.match(s) if out is None else None
    if lm and has_fa(lm.group(2)):
        inner = translate_with(cat, lm.group(2), depth)
        return text if inner == lm.group(2) else lead + lm.group(1) + inner + trail
    if out is None:
        m = _TRAIL_RE.match(s)
        if m and m.group(1) and has_fa(m.group(1)):
            base = _lookup(cat, m.group(1).strip(), depth)
            if base is not None:
                tail = re.sub(r"\s+", " ", latinize(m.group(2)))
                tail = re.sub(r"^ (?=[.:;,!?])", "", tail)
                out = base + tail
    if out is None and depth < 2:
        parts = _SPLIT_RE.split(s)
        if len(parts) > 1:
            tr = [latinize(p) if i % 2 == 1 else (translate_with(cat, p, depth + 1) if has_fa(p) else p)
                  for i, p in enumerate(parts)]
            fa_idx = [i for i in range(0, len(parts), 2) if has_fa(parts[i])]
            done = sum(1 for i in fa_idx if tr[i] != parts[i])
            if done and done * 2 >= len(fa_idx):
                out = "".join(tr)
    return text if out is None else lead + latinize(out) + trail


_CATALOG: Catalog | None = None
_DICT_CANDIDATES = (Path(__file__).resolve().parent / "i18n_en.json", Path(__file__).resolve().parent.parent / "i18n_en.json")


def catalog() -> Catalog:
    global _CATALOG
    if _CATALOG is None:
        data: dict[str, str] = {}
        for f in _DICT_CANDIDATES:
            if f.exists():
                data = json.loads(f.read_text(encoding="utf-8"))
                break
        _CATALOG = Catalog(data)
    return _CATALOG


def lang_from_headers(headers: Any) -> str:
    v = (headers.get("x-lang") or headers.get("accept-language") or "").strip().lower()
    return "en" if v.startswith("en") else "fa"


def set_lang(lang: str) -> contextvars.Token:
    return _LANG.set("en" if lang == "en" else "fa")


def get_lang() -> str:
    return _LANG.get()


def tr(text: Any, lang: str | None = None) -> Any:
    if not isinstance(text, str) or (lang or _LANG.get()) != "en":
        return text
    return translate_with(catalog(), text)


def tr_deep(obj: Any) -> Any:
    if _LANG.get() != "en":
        return obj
    if isinstance(obj, str):
        return tr(obj)
    if isinstance(obj, list):
        return [tr_deep(x) for x in obj]
    if isinstance(obj, dict):
        return {k: tr_deep(v) for k, v in obj.items()}
    return obj


_SHEET_BAD = re.compile(r"[\[\]:*?/\\]")


def sheet_title_en(title: str) -> str:
    t = translate_with(catalog(), title)
    if t == title:
        return title
    return _SHEET_BAD.sub(" ", t)[:31].strip() or title


def restore_sheet_titles(wb: Any, fa_titles: Any) -> Any:
    names = set(wb.sheetnames)
    for fa in fa_titles:
        if fa in names:
            continue
        en = sheet_title_en(fa)
        if en != fa and en in names:
            wb[en].title = fa
            names = set(wb.sheetnames)
    return wb


def localize_workbook(wb: Any, skip: Any = None) -> Any:
    if _LANG.get() != "en":
        return wb
    used: set[str] = set()
    for ws in wb.worksheets:
        orig = ws.title
        try:
            ws.sheet_view.rightToLeft = False
        except Exception:
            pass
        for row in ws.iter_rows():
            for c in row:
                if isinstance(c.value, str) and has_fa(c.value):
                    if skip is not None and skip(orig, c.row, c.column):
                        continue
                    c.value = tr(c.value)
                    al = c.alignment
                    if al is not None and al.horizontal == "right":
                        c.alignment = al.copy(horizontal="left")
        for hf in (ws.oddFooter, ws.evenFooter, ws.firstFooter, ws.oddHeader, ws.evenHeader, ws.firstHeader):
            for part in (hf.left, hf.center, hf.right):
                if part.text and has_fa(part.text):
                    part.text = tr(part.text)
        t = sheet_title_en(orig)
        base, i = t, 2
        while t.lower() in used:
            suffix = f" {i}"
            t = base[: 31 - len(suffix)] + suffix
            i += 1
        if t != orig:
            ws.title = t
        used.add(ws.title.lower())
    return wb


_TEXT_NODE_RE = re.compile(r">([^<>]+)<")
_ATTR_RE = re.compile(r'(\b(?:title|alt|placeholder|aria-label)=")([^"]*)(")')


def localize_html(html: str) -> str:
    if _LANG.get() != "en" or not has_fa(html):
        return html
    out = _TEXT_NODE_RE.sub(lambda m: ">" + (tr(m.group(1)) if has_fa(m.group(1)) else m.group(1)) + "<", html)
    out = _ATTR_RE.sub(lambda m: m.group(1) + tr(m.group(2)) + m.group(3), out)
    out = re.sub(r'\bdir="rtl"', 'dir="ltr"', out)
    out = re.sub(r'\blang="fa(-IR)?"', 'lang="en"', out)
    return out


def localize_css(css: str) -> str:
    if _LANG.get() != "en":
        return css
    css = re.sub(r"direction\s*:\s*rtl", "direction: ltr", css)
    css = re.sub(r"text-align\s*:\s*right", "text-align: left", css)
    return css


class _Unchanged(Exception):
    """پاسخ موفق: بدنه (یا بدنهٔ با پیام ترجمه‌شده) همان‌طور که هست فرستاده شود."""


# Restructure phase 3C: core translates the message of small successful JSON responses too (v8.3.2); the budget
# module never did, so budget_svc/i18n.py sets this to False after running this source.
TRANSLATE_OK_MESSAGES = True
_OK_MAX = 8192   # پاسخ موفقِ بزرگ‌تر (فهرست طرح‌ها و…) بافر نمی‌شود؛ پیام سیستمی همیشه کوچک است


class LangMiddleware:

    def __init__(self, app: Any) -> None:
        self.app = app

    async def __call__(self, scope: dict, receive: Any, send: Any) -> None:
        if scope.get("type") != "http":
            await self.app(scope, receive, send)
            return
        headers = {k.decode("latin-1").lower(): v.decode("latin-1") for k, v in scope.get("headers") or []}
        lang = lang_from_headers(headers)
        token = set_lang(lang)
        try:
            if lang != "en":
                await self.app(scope, receive, send)
                return
            state: dict[str, Any] = {"start": None, "body": b"", "json": False}

            async def _send(msg: dict) -> None:
                if msg["type"] == "http.response.start":
                    hs = {k.decode("latin-1").lower(): v.decode("latin-1") for k, v in msg.get("headers") or []}
                    code = msg.get("status", 200)
                    is_json = "json" in hs.get("content-type", "")
                    # v8.3.2: پیامِ پاسخ موفقِ کوچک هم («کد تأیید پیامک شد»، «رمز عبور تغییر کرد») — پیش‌تر فقط خطاها
                    length = hs.get("content-length", "")
                    small_ok = (TRANSLATE_OK_MESSAGES and 200 <= code < 300 and is_json and length.isdigit()
                                and int(length) <= _OK_MAX)
                    if (code >= 400 and is_json) or small_ok:
                        state["start"] = msg
                        state["json"] = True
                        state["ok"] = code < 400
                        return
                    await send(msg)
                    return
                if msg["type"] == "http.response.body" and state["json"]:
                    state["body"] += msg.get("body", b"")
                    if msg.get("more_body"):
                        return
                    body = state["body"]
                    try:
                        data = json.loads(body or b"null")
                        if state.get("ok"):
                            # پاسخ موفق: فقط پیامِ سطح بالا؛ دادهٔ کاربر (فهرست‌ها، فیلدهای دیگر) دست نمی‌خورد
                            if isinstance(data, dict) and isinstance(data.get("message"), str):
                                en = tr(data["message"])
                                if en != data["message"]:
                                    data["message"] = en
                                    body = json.dumps(data, ensure_ascii=False).encode("utf-8")
                            raise _Unchanged
                        if isinstance(data, dict):
                            for k in ("detail", "message", "error"):
                                if k in data:
                                    data[k] = tr_deep(data[k])
                            if isinstance(data.get("errors"), list):
                                data["errors"] = [
                                    {**e, "message": tr(e.get("message"))} if isinstance(e, dict) else e for e in data["errors"]]
                        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
                    except (ValueError, TypeError, _Unchanged):
                        pass
                    start = state["start"]
                    hdrs = [(k, v) for k, v in start.get("headers") or [] if k.lower() != b"content-length"]
                    hdrs.append((b"content-length", str(len(body)).encode()))
                    await send({**start, "headers": hdrs})
                    await send({"type": "http.response.body", "body": body})
                    return
                await send(msg)

            await self.app(scope, receive, _send)
        finally:
            _LANG.reset(token)

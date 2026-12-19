
from __future__ import annotations

from pathlib import Path
from urllib.parse import unquote, urlparse

FONT_DIR = (Path(__file__).resolve().parent.parent / "assets" / "fonts").resolve()

# Restructure phase 3C: one renderer for core and the budget module. These name each side's own modules;
# budget_svc/pdf.py runs this source and sets its own values (and its own FONT_DIR / FONT_FACE_CSS).
SERVICE = "core"
I18N_MODULE = "app.core.i18n"
BRANDING_MODULE = "app.core.branding"
METRICS_MODULE = "app.core.metrics_lite"


def font_face_css(font_dir: Path) -> str:
    return f"""
@font-face {{ font-family: 'Vazirmatn'; font-weight: 400; font-style: normal;
             src: url('{(font_dir / "Vazirmatn-Regular.ttf").as_uri()}') format('truetype'); }}
@font-face {{ font-family: 'Vazirmatn'; font-weight: 700; font-style: normal;
             src: url('{(font_dir / "Vazirmatn-Bold.ttf").as_uri()}') format('truetype'); }}
"""


FONT_FACE_CSS = font_face_css(FONT_DIR)


class BlockedResource(ValueError):
    pass


def _font_file(url: str) -> Path | None:
    parsed = urlparse(url)
    if parsed.scheme != "file":
        return None
    path = Path(unquote(parsed.path)).resolve()
    return path if path.is_relative_to(FONT_DIR) and path.is_file() else None


def _make_fetcher():
    from weasyprint.urls import URLFetcher, URLFetcherResponse

    class SafeURLFetcher(URLFetcher):
        def __init__(self) -> None:
            super().__init__(timeout=5, allowed_protocols={"data", "file"}, allow_redirects=False)

        def fetch(self, url, headers=None):
            scheme = urlparse(url).scheme
            if scheme == "data":
                return super().fetch(url)
            font = _font_file(url)
            if font is not None:
                return URLFetcherResponse(url, font.open("rb"), {"Content-Type": "font/ttf"})
            raise BlockedResource(f"PDF اجازهٔ بارگیری این منبع را ندارد: {scheme}://…")

    return SafeURLFetcher()


def safe_url_fetcher(url: str):
    return _make_fetcher().fetch(url)


def render_pdf(html: str, css: str = "") -> bytes:
    from weasyprint import CSS, HTML
    from weasyprint.text.fonts import FontConfiguration

    font_config = FontConfiguration()
    fetcher = _make_fetcher()
    import importlib
    branding = importlib.import_module(BRANDING_MODULE)
    i18n = importlib.import_module(I18N_MODULE)
    html = i18n.localize_html(html)
    css = i18n.localize_css(css)
    footer = branding.PDF_FOOTER_CSS_EN if i18n.get_lang() == "en" else branding.PDF_FOOTER_CSS
    sheet = CSS(string=FONT_FACE_CSS + css + footer, font_config=font_config, url_fetcher=fetcher)
    with importlib.import_module(METRICS_MODULE).timed(SERVICE, "pdf"):
        out = HTML(string=html, url_fetcher=fetcher, base_url=FONT_DIR.as_uri() + "/").write_pdf(
            stylesheets=[sheet], font_config=font_config,
        )
    return out

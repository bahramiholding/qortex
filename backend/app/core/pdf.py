
from __future__ import annotations

from pathlib import Path
from urllib.parse import unquote, urlparse

FONT_DIR = (Path(__file__).resolve().parent.parent / "assets" / "fonts").resolve()

FONT_FACE_CSS = f"""
@font-face {{ font-family: 'Vazirmatn'; font-weight: 400; font-style: normal;
             src: url('{(FONT_DIR / "Vazirmatn-Regular.ttf").as_uri()}') format('truetype'); }}
@font-face {{ font-family: 'Vazirmatn'; font-weight: 700; font-style: normal;
             src: url('{(FONT_DIR / "Vazirmatn-Bold.ttf").as_uri()}') format('truetype'); }}
"""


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
    from app.core.branding import PDF_FOOTER_CSS, PDF_FOOTER_CSS_EN
    from app.core.i18n import localize_css, localize_html, get_lang
    html = localize_html(html)
    css = localize_css(css)
    footer = PDF_FOOTER_CSS_EN if get_lang() == "en" else PDF_FOOTER_CSS
    sheet = CSS(string=FONT_FACE_CSS + css + footer, font_config=font_config, url_fetcher=fetcher)
    from app.core.metrics_lite import timed
    with timed("core", "pdf"):
        out = HTML(string=html, url_fetcher=fetcher, base_url=FONT_DIR.as_uri() + "/").write_pdf(
            stylesheets=[sheet], font_config=font_config,
        )
    return out

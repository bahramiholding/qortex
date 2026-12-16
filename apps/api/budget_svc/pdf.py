
from __future__ import annotations

from pathlib import Path
from urllib.parse import unquote, urlparse

FONT_DIR = (Path(__file__).resolve().parent / "assets" / "fonts").resolve()

FONT_FACE_CSS = f"""
@font-face {{ font-family: 'Vazirmatn'; font-weight: 400; src: url('{(FONT_DIR / "Vazirmatn-Regular.ttf").as_uri()}') format('truetype'); }}
@font-face {{ font-family: 'Vazirmatn'; font-weight: 700; src: url('{(FONT_DIR / "Vazirmatn-Bold.ttf").as_uri()}') format('truetype'); }}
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
            if urlparse(url).scheme == "data":
                return super().fetch(url)
            font = _font_file(url)
            if font is not None:
                return URLFetcherResponse(url, font.open("rb"), {"Content-Type": "font/ttf"})
            raise BlockedResource("PDF اجازهٔ بارگیری این منبع را ندارد")

    return SafeURLFetcher()


def render_pdf(html: str, css: str = "") -> bytes:
    from weasyprint import CSS, HTML
    from weasyprint.text.fonts import FontConfiguration

    fc = FontConfiguration()
    fetcher = _make_fetcher()
    from .branding import PDF_FOOTER_CSS, PDF_FOOTER_CSS_EN
    from .i18n import localize_css, localize_html, get_lang
    html = localize_html(html)
    css = localize_css(css)
    footer = PDF_FOOTER_CSS_EN if get_lang() == "en" else PDF_FOOTER_CSS
    sheet = CSS(string=FONT_FACE_CSS + css + footer, font_config=fc, url_fetcher=fetcher)
    from .metrics_lite import timed
    with timed("budget", "pdf"):
        out = HTML(string=html, url_fetcher=fetcher, base_url=FONT_DIR.as_uri() + "/").write_pdf(
            stylesheets=[sheet], font_config=fc)
    return out

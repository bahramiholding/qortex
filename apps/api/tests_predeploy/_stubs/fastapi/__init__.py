"""حداقلِ fastapi فقط برای اجرای آزمون‌های واحدِ بی‌شبکه (وقتی fastapi نصب نیست).
روی سرور/CI که fastapi واقعی نصب است، این مسیر در sys.path بعد از site-packages می‌آید و استفاده نمی‌شود."""


class HTTPException(Exception):
    def __init__(self, status_code: int = 500, detail=None, headers=None):
        super().__init__(detail)
        self.status_code, self.detail, self.headers = status_code, detail, headers


class _Status:
    def __getattr__(self, name):
        try:
            return int(name.split("_")[1])
        except Exception:
            return 0


status = _Status()


def Depends(dependency=None, **_kw):  # noqa: N802 — همان امضای fastapi؛ فقط برای import در آزمون
    return dependency


class Request:  # فقط برای نوع‌نویسی در ماژول‌هایی که آزمون import می‌کند
    pass

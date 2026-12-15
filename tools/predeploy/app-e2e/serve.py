#!/usr/bin/env python3
"""سرور ایستای تک‌صفحه‌ای برای dist/ (مسیر بی‌پسوندِ ناشناخته → index.html؛ فایل ناموجود → ۴۰۴)."""
import functools, http.server, sys
from pathlib import Path
DIST = Path(sys.argv[1]).resolve(); PORT = int(sys.argv[2]) if len(sys.argv) > 2 else 8790
class H(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
    def send_head(self):
        p = (DIST / self.path.split("?")[0].lstrip("/")).resolve()
        if not str(p).startswith(str(DIST)) or not p.is_file():
            if "." in self.path.split("?")[0].rsplit("/", 1)[-1]:   # فایل ناموجود (sw.js و …) → ۴۰۴ واقعی
                self.send_error(404)
                return None
            self.path = "/index.html"
        return super().send_head()
http.server.ThreadingHTTPServer(("127.0.0.1", PORT), functools.partial(H, directory=str(DIST))).serve_forever()

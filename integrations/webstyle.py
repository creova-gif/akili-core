# ============================================================
# AKILI WEB PAGES — shared branded shell
# One render helper so every OAuth / status / legal page
# ships the same brand system (web/css/brand.css).
# ============================================================

from aiohttp import web

_FONTS = (
    "https://fonts.googleapis.com/css2?"
    "family=Space+Grotesk:wght@400;500;600;700"
    "&family=Inter:wght@400;500;600"
    "&family=IBM+Plex+Mono:wght@400;500"
    "&display=swap"
)

_MARK_SVG = """<svg class="pg-mark" viewBox="0 0 96 96" xmlns="http://www.w3.org/2000/svg" aria-hidden="true"><g fill="#3A4150"><circle cx="9.6" cy="9.6" r="3.2"/><circle cx="28.6" cy="9.6" r="3.2"/><circle cx="66.6" cy="9.6" r="3.2"/><circle cx="85.6" cy="9.6" r="3.2"/><circle cx="9.6" cy="28.6" r="3.2"/><circle cx="47.6" cy="28.6" r="3.2"/><circle cx="85.6" cy="28.6" r="3.2"/><circle cx="9.6" cy="47.6" r="3.2"/><circle cx="85.6" cy="47.6" r="3.2"/><circle cx="9.6" cy="66.6" r="3.2"/><circle cx="28.6" cy="66.6" r="3.2"/><circle cx="47.6" cy="66.6" r="3.2"/><circle cx="66.6" cy="66.6" r="3.2"/><circle cx="85.6" cy="66.6" r="3.2"/><circle cx="28.6" cy="85.6" r="3.2"/><circle cx="47.6" cy="85.6" r="3.2"/><circle cx="66.6" cy="85.6" r="3.2"/></g><g fill="#F4F1EA"><circle cx="28.6" cy="28.6" r="4.6"/><circle cx="66.6" cy="28.6" r="4.6"/><circle cx="28.6" cy="47.6" r="4.6"/><circle cx="47.6" cy="47.6" r="4.6"/><circle cx="66.6" cy="47.6" r="4.6"/><circle cx="28.6" cy="66.6" r="4.6"/><circle cx="66.6" cy="66.6" r="4.6"/><circle cx="9.6" cy="85.6" r="4.6"/><circle cx="85.6" cy="85.6" r="4.6"/></g><circle cx="47.6" cy="9.6" r="5.6" fill="#E8A13D"/></svg>"""


def page(title: str, inner: str, *, status: int = 200,
         wide: bool = False, center: bool = False) -> web.Response:
    """Render a branded standalone page around `inner` HTML."""
    classes = "pg-box"
    if wide:
        classes += " pg-box--wide"
    if center:
        classes += " pg-box--center"
    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8"/>
<meta name="viewport" content="width=device-width, initial-scale=1.0"/>
<title>AKILI — {title}</title>
<link rel="icon" type="image/svg+xml" href="/web/assets/symbol.svg"/>
<link href="{_FONTS}" rel="stylesheet"/>
<link rel="stylesheet" href="/web/css/brand.css"/>
</head>
<body>
<div class="pg">
  <div class="{classes}">
    {_MARK_SVG}
    {inner}
  </div>
</div>
</body>
</html>"""
    return web.Response(text=html, content_type="text/html", status=status)


def doc_page(title: str, inner: str, *, status: int = 200) -> web.Response:
    """Render a branded long-form document page (privacy, terms)."""
    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8"/>
<meta name="viewport" content="width=device-width, initial-scale=1.0"/>
<title>{title} — AKILI</title>
<link rel="icon" type="image/svg+xml" href="/web/assets/symbol.svg"/>
<link href="{_FONTS}" rel="stylesheet"/>
<link rel="stylesheet" href="/web/css/brand.css"/>
</head>
<body>
<div class="doc">
  {inner}
</div>
</body>
</html>"""
    return web.Response(text=html, content_type="text/html", status=status)

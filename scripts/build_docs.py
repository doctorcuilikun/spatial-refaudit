# -*- coding: utf-8 -*-
"""Render docs/*.md into a self-contained static site (site/).

No build tool required beyond `markdown` and `pygments` (both optional for the
site's code blocks; plain <pre><code> is emitted if pygments is missing).

    python scripts/build_docs.py
"""
from __future__ import annotations

import os
import re
import sys

try:
    import markdown
except ImportError:  # pragma: no cover
    sys.exit("pip install markdown")

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DOCS = os.path.join(ROOT, "docs")
SITE = os.path.join(ROOT, "site")

PAGES = [("index", "Overview"), ("thresholds", "Thresholds"),
         ("validation", "Validation"), ("api", "API")]

CSS = """
:root{--bg:#ffffff;--fg:#1c2430;--muted:#5b6b7c;--line:#e3e8ee;--accent:#0f766e;--code:#f5f7fa}
*{box-sizing:border-box}
body{margin:0;font:16px/1.65 -apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,"Helvetica Neue",Arial,"PingFang SC","Microsoft YaHei",sans-serif;color:var(--fg);background:var(--bg)}
.wrap{display:grid;grid-template-columns:240px minmax(0,1fr);max-width:1080px;margin:0 auto;gap:40px;padding:0 24px}
nav{position:sticky;top:0;align-self:start;padding:36px 0;border-right:1px solid var(--line);height:100vh}
nav .brand{font-weight:700;font-size:18px;letter-spacing:.2px;margin-bottom:4px}
nav .sub{color:var(--muted);font-size:12px;margin-bottom:22px}
nav a{display:block;padding:6px 0;color:var(--muted);text-decoration:none;font-size:14px}
nav a:hover{color:var(--accent)}
nav a.active{color:var(--accent);font-weight:600}
main{padding:36px 0 80px;min-width:0}
h1{font-size:30px;line-height:1.25;margin:.2em 0 .6em}
h2{font-size:21px;margin:2em 0 .6em;padding-top:.4em;border-top:1px solid var(--line)}
h3{font-size:17px;margin:1.6em 0 .4em}
p,li{color:var(--fg)}
a{color:var(--accent)}
code{background:var(--code);padding:1px 5px;border-radius:4px;font-size:.9em;font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace}
pre{background:#0f172a;color:#e6edf3;padding:14px 16px;border-radius:8px;overflow:auto;font-size:13px;line-height:1.5}
pre code{background:none;color:inherit;padding:0}
table{border-collapse:collapse;width:100%;margin:1em 0;font-size:14px}
th,td{border:1px solid var(--line);padding:8px 10px;text-align:left;vertical-align:top}
th{background:#f8fafc;font-weight:600}
blockquote{margin:1.2em 0;padding:.2em 1em;border-left:3px solid var(--accent);color:var(--muted)}
hr{border:none;border-top:1px solid var(--line);margin:2.4em 0}
footer{padding:28px 0;border-top:1px solid var(--line);color:var(--muted);font-size:13px}
@media (max-width:820px){.wrap{grid-template-columns:1fr}nav{position:static;height:auto;border-right:none;border-bottom:1px solid var(--line);padding-bottom:16px}nav a{display:inline-block;margin-right:14px}}
"""

TEMPLATE = """<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{title} · refaudit</title>
<meta name="description" content="A-priori audit of reference representability for spatial deconvolution">
<style>{css}</style></head>
<body><div class="wrap">
<nav><div class="brand">refaudit</div><div class="sub">v{version} · MIT</div>
{nav}
</nav>
<main>
{body}
<footer>refaudit v{version} · MIT · built from docs/ with <code>scripts/build_docs.py</code></footer>
</main></div></body></html>
"""


def version() -> str:
    init = os.path.join(ROOT, "refaudit", "__init__.py")
    m = re.search(r'__version__ = "([^"]+)"', open(init, encoding="utf-8").read())
    return m.group(1) if m else "0.0.0"


def main() -> int:
    os.makedirs(SITE, exist_ok=True)
    ver = version()
    md = markdown.Markdown(extensions=["tables", "fenced_code", "toc", "sane_lists"])
    nav = "\n".join(
        f'<a href="{name}.html" class="{{cls}}">{label}</a>' for name, label in PAGES)
    for name, label in PAGES:
        src = os.path.join(DOCS, name + ".md")
        if not os.path.exists(src):
            print(f"[docs] skip missing {name}.md")
            continue
        md.reset()
        body = md.convert(open(src, encoding="utf-8").read())
        page_nav = nav.format(cls="")  # placeholder replacement below
        page_nav = "\n".join(
            f'<a href="{n}.html" class="{"active" if n == name else ""}">{lb}</a>'
            for n, lb in PAGES)
        html = TEMPLATE.format(title=label, css=CSS, nav=page_nav, body=body,
                               version=ver)
        with open(os.path.join(SITE, name + ".html"), "w", encoding="utf-8") as f:
            f.write(html)
        print(f"[docs] wrote site/{name}.html")
    # index.html at site root
    idx = os.path.join(SITE, "index.html")
    if os.path.exists(idx):
        print("[docs] site ready:", SITE)
    return 0


if __name__ == "__main__":
    sys.exit(main())

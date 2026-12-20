#!/usr/bin/env python3
"""Writes sitemap.xml from the pages themselves: every index.html that may be indexed, with the day it last changed in git
(today for pages with changes not committed yet). Run it before committing a page: python3 scripts/sitemap.py"""
import datetime, re, subprocess
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
git = lambda *a: subprocess.run(["git", "-C", ROOT, *a], capture_output=True, text=True, check=True).stdout.strip()
out = []
for page in sorted(ROOT.glob("**/index.html"), key=lambda p: (len(p.parts), str(p))):
    text = page.read_text()
    if "noindex" in text:
        continue
    url = re.search(r'<link rel="canonical" href="([^"]+)"', text)[1]
    changed = datetime.date.today().isoformat() if git("status", "--porcelain", "--", str(page)) else git("log", "-1", "--format=%cs", "--", str(page))
    out.append(f"  <url>\n    <loc>{url}</loc>\n    <lastmod>{changed}</lastmod>\n  </url>\n")
(ROOT / "sitemap.xml").write_text('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + "".join(out) + "</urlset>\n")
print(len(out), "pages")

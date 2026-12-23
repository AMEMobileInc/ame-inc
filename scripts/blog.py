#!/usr/bin/env python3
"""Builds the blog index from the posts themselves: blog/<slug>/index.html, newest first.

    python3 scripts/blog.py

Writes the post list in blog/index.html (between the BLOG-LIST markers) and blog.json, which the home page's #blog
section shows (the newest three). A post needs a <title>, meta description, og:image, canonical link and
article:published_time. Run it after adding or changing a post, then scripts/sitemap.py. Standard library only."""
import html, json, re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
meta = lambda text, attr, name: (re.search(rf'<meta {attr}="{re.escape(name)}" content="([^"]*)"', text) or [None, ""])[1]
posts = []
for page in (ROOT / "blog").glob("*/index.html"):
    text = page.read_text()
    title = html.unescape(meta(text, "property", "og:title") or re.search(r"<title>([^<|]+)", text)[1].strip())
    posts.append({
        "title": title,
        "date": meta(text, "property", "article:published_time"),
        "link": f"/blog/{page.parent.name}/",
        "description": html.unescape(meta(text, "name", "description")),
        "image": meta(text, "property", "og:image").replace("https://amemobile.ca", ""),
    })
posts.sort(key=lambda p: (p["date"], p["title"]), reverse=True)
(ROOT / "blog.json").write_text(json.dumps(posts, ensure_ascii=False, indent=2) + "\n")

def card(p):
    from datetime import date
    day = date.fromisoformat(p["date"]).strftime("%B %-d, %Y")
    e = lambda s: html.escape(s, quote=True)
    return (f'  <a class="post-card" href="{e(p["link"])}"><img src="{e(p["image"])}" alt="" loading="lazy"/>'
            f'<div><time datetime="{e(p["date"])}">{day}</time><h2>{e(p["title"])}</h2><p>{e(p["description"])}</p></div></a>\n')

index = ROOT / "blog" / "index.html"
text = index.read_text()
text = re.sub(r"(<!-- BLOG-LIST -->\n).*?(  <!-- /BLOG-LIST -->)", lambda m: m[1] + "".join(map(card, posts)) + m[2], text, flags=re.S)
index.write_text(text)
print(len(posts), "posts")

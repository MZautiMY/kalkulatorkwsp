#!/usr/bin/env python3
"""Render the EPF tips feeds into static HTML so the tips exist without JavaScript.

Run from the repo root (or anywhere):
    python scripts/render-tips.py

Feeds -> pages:
    epf-updates.json     (English) -> index.html     (site root, English page)
    ms/epf-updates.json  (Malay)   -> ms/index.html  (Malay page)

Idempotent: it only rewrites what sits between the TIPS:START / TIPS:END
markers inside #tipsGrid and the text of #jsonFeedStatusBadge.
Run this after the daily-tips cron edits the JSON feeds, then commit the
two HTML files with the JSON.
"""
from __future__ import annotations

import html
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

MAP = [
    ("epf-updates.json", "index.html", "Updated", "https://kalkulatorkwsp.my/"),
    ("ms/epf-updates.json", "ms/index.html", "Dikemas kini", "https://kalkulatorkwsp.my/ms/"),
]

START = "<!-- TIPS:START"
END = "<!-- TIPS:END -->"


def cards_html(tips: list[dict]) -> str:
    out = []
    for t in tips:
        title = html.escape(str(t.get("title", "")).strip(), quote=False)
        body = html.escape(str(t.get("body", "")).strip(), quote=False)
        out.append(
            '          <div class="rounded-2xl border border-slate-200 bg-slate-50 p-4">\n'
            f'            <h3 class="text-sm font-extrabold text-slate-900 mb-1.5">{title}</h3>\n'
            f'            <p class="text-xs text-slate-600 leading-relaxed">{body}</p>\n'
            '          </div>'
        )
    return "\n".join(out)


def sync_sitemap(loc: str, updated: str) -> None:
    """Keep the <lastmod> of one sitemap entry in step with the feed's updated date."""
    if not updated:
        return
    p = ROOT / "sitemap.xml"
    if not p.exists():
        return
    s = p.read_text(encoding="utf-8")
    pat = re.compile(
        r"(<url>\s*<loc>" + re.escape(loc) + r"</loc>\s*<lastmod>)[^<]*(</lastmod>)"
    )
    s, n = pat.subn(lambda m: m.group(1) + updated + m.group(2), s)
    if n:
        p.write_text(s, encoding="utf-8", newline="")


def render(feed_rel: str, page_rel: str, badge_word: str, loc: str) -> None:
    feed = ROOT / feed_rel
    page = ROOT / page_rel
    data = json.loads(feed.read_text(encoding="utf-8"))
    tips = data.get("tips") or []
    if not tips:
        raise SystemExit(f"{feed} has no tips")
    updated = html.escape(str(data.get("updated", "")).strip())

    s = page.read_text(encoding="utf-8")
    i0 = s.find(START)
    i1 = s.find(END)
    if i0 < 0 or i1 < 0 or i1 < i0:
        raise SystemExit(f"TIPS:START / TIPS:END markers missing in {page}")
    line_end = s.find("\n", i0)
    if line_end < 0:
        raise SystemExit(f"malformed TIPS:START marker in {page}")
    line_end += 1
    s = s[:line_end] + cards_html(tips) + "\n" + s[i1:]

    s, n = re.subn(
        r'(<span id="jsonFeedStatusBadge"[^>]*>)[^<]*(</span>)',
        lambda m: f'{m.group(1)}{badge_word} {updated}{m.group(2)}',
        s,
        count=1,
    )
    if n != 1:
        raise SystemExit(f"#jsonFeedStatusBadge not found in {page}")

    page.write_text(s, encoding="utf-8", newline="")
    sync_sitemap(loc, updated)
    print(f"{page_rel}: {len(tips)} tips, updated {updated}")


if __name__ == "__main__":
    for feed_rel, page_rel, badge, loc in MAP:
        render(feed_rel, page_rel, badge, loc)

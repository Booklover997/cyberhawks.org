#!/usr/bin/env python3
"""Generate the meetings pages from the markdown minutes in _meetings/.

Reads every _meetings/*.md file (Jekyll-style front matter + markdown body),
renders one styled HTML page per meeting, and rebuilds meetings/index.html
with a year accordion linking to each meeting. Runs at deploy time, so the
meetings page updates automatically whenever a new minutes file is pushed.

Usage: python3 build_meetings.py
"""

import html as htmlmod
import re
import sys
from datetime import date
from pathlib import Path

REPO = Path(__file__).resolve().parent
SRC = REPO / "_meetings"
OUT = REPO / "meetings"
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun",
          "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]

NAV_LINKS = [("Learn", "learn/"), ("News", "news/"), ("Events", "events/"),
             ("Activities", "activities/"), ("Meetings", "meetings/"),
             ("Governance", "governance/"), ("Contributing", "contributing/")]

ARROW_SVG = ('<svg class="acc-arrow" width="16" height="16" viewBox="0 0 24 24" '
             'fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" '
             'stroke-linejoin="round" aria-hidden="true"><polyline points="6 9 12 15 18 9"></polyline>'
             '</svg>')


# ---------------------------------------------------------------- front matter

def parse_front_matter(text):
    """Split Jekyll-style --- front matter --- from the markdown body."""
    text = text.lstrip("\ufeff").replace("\r\n", "\n")
    m = re.match(r"\A---\s*\n(.*?)\n---\s*\n?", text, re.S)
    meta = {}
    if m:
        text = text[m.end():]
        for line in m.group(1).splitlines():
            if ":" in line:
                key, _, val = line.partition(":")
                meta[key.strip()] = val.strip()
    return meta, text


# ------------------------------------------------------------------- markdown

def inline(md):
    """Render inline markdown (already-escaped input) to HTML."""
    md = re.sub(r"`([^`]+)`", r"<code>\1</code>", md)
    # root-relative site links in minutes (e.g. /governance) -> up one level, internal
    md = re.sub(r"\[([^\]]+)\]\((/[^)\s]*)\)",
                lambda m: f'<a href="../{m.group(2).lstrip("/")}">{m.group(1)}</a>', md)
    md = re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)",
                r'<a href="\2" target="_blank" rel="noopener">\1</a>', md)
    md = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", md)
    md = re.sub(r"(?<!\*)\*([^*\n]+)\*(?!\*)", r"<em>\1</em>", md)
    return md


def md_to_html(text):
    """Convert a limited markdown subset to HTML (stdlib only).

    Supports headings, bullet/numbered lists with nesting, bold, italic,
    inline code, links, and paragraphs. Wrapped lines are joined the way
    markdown soft-wraps them.
    """
    lines = text.replace("\r\n", "\n").split("\n")

    # Pass 1: join soft-wrapped lines. A line continues the previous one if
    # it is not blank, not a heading, and not a new list item.
    joined = []
    list_re = re.compile(r"^\s*(?:[-*+]|\d+\.)\s+")
    for line in lines:
        stripped = line.strip()
        if not stripped:
            joined.append("")
        elif stripped.startswith("#") or list_re.match(line):
            joined.append(line)
        elif joined and joined[-1] and not joined[-1].startswith("#"):
            joined[-1] = joined[-1].rstrip() + " " + stripped
        else:
            joined.append(line)

    out = []
    # Pass 2: blocks separated by blank lines.
    block = []

    def flush():
        if not block:
            return
        first = block[0]
        if list_re.match(first):
            out.append(render_list(block))
        else:
            para = " ".join(block)
            out.append(f"<p>{inline(htmlmod.escape(para))}</p>")
        block.clear()

    for line in joined:
        stripped = line.strip()
        if not stripped:
            flush()
            continue
        hm = re.match(r"^(#{1,6})\s+(.*)$", stripped)
        if hm:
            flush()
            level = min(len(hm.group(1)) + 1, 6)  # shift down: page h1 is the title
            out.append(f"<h{level}>{inline(htmlmod.escape(hm.group(2)))}</h{level}>")
            continue
        block.append(stripped)
    flush()
    return "\n".join(out)


def render_list(items):
    """Render list-marker lines (with indent-based nesting) to <ul>/<ol>."""
    out = []
    stack = []  # list of (indent, ordered)
    for line in items:
        indent = len(line) - len(line.lstrip())
        m = re.match(r"^\s*(?:([-*+])|(\d+)\.)\s+(.*)$", line)
        marker, _, content = m.group(1), m.group(2), m.group(3)
        ordered = marker is None
        level_indent = indent // 2
        while stack and stack[-1][0] > level_indent:
            tag = "ol" if stack[-1][1] else "ul"
            out.append(f"</li></{tag}>")
            stack.pop()
        if not stack or stack[-1][0] < level_indent:
            tag = "ol" if ordered else "ul"
            out.append(f"<{tag}>")
            stack.append((level_indent, ordered))
        elif stack[-1][1] != ordered:
            # sibling marker type changed at same level: close and reopen
            tag = "ol" if stack[-1][1] else "ul"
            out.append(f"</li></{tag}>")
            stack.pop()
            tag = "ol" if ordered else "ul"
            out.append(f"<{tag}>")
            stack.append((level_indent, ordered))
        else:
            out.append("</li>")
        out.append(f"<li>{inline(htmlmod.escape(content))}")
    while stack:
        tag = "ol" if stack[-1][1] else "ul"
        out.append(f"</li></{tag}>")
        stack.pop()
    return "\n".join(out)


# ------------------------------------------------------------------- template

def fmt_date(d):
    return f"{MONTHS[d.month - 1]} {d.day}, {d.year}"


def pretty(text):
    """Escape + typographic apostrophe, like the hand-authored pages."""
    return htmlmod.escape(text).replace("&#x27;", "&rsquo;")


def page(title, description, body_html, meta_desc):
    nav = "\n".join(
        f'        <a class="underline" href="../{href}">{label}</a>'
        for label, href in NAV_LINKS)
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="description" content="{htmlmod.escape(meta_desc)}">
  <title>{htmlmod.escape(title)} · CyberHawks</title>
  <link rel="icon" href="../favicon.ico" sizes="any">
  <link rel="icon" type="image/png" sizes="32x32" href="../favicon-32.png">
  <link rel="apple-touch-icon" sizes="180x180" href="../favicon-180.png">
  <link rel="stylesheet" href="../assets/css/style.css?v=20261209">
  <script src="../assets/js/main.js?v=20261209" defer></script>
</head>
<body>
  <a class="skip-link" href="#main">Skip to content</a>
  <div class="progress-bar" aria-hidden="true"></div>
  <header>
    <div class="flex nav">
      <a class="brand" href="../">
        <img src="../assets/images/logo.svg" alt="CyberHawks">
        <h2>CyberHawks</h2>
      </a>
      <button class="nav-toggle" aria-label="Toggle menu" aria-expanded="false">
        <span></span><span></span><span></span>
      </button>
      <nav>
{nav}
      </nav>
    </div>
  </header>
  <main id="main">
<div class="content">
  <span class="kicker">Club records</span>
  <h1>{htmlmod.escape(title)}</h1>
  <div class="minutes-date">{htmlmod.escape(description)}</div>
  <div class="page-body meeting-body">
{body_html}
    <p class="back-link"><a href="index.html">&laquo; All meetings</a></p>
  </div>
</div>
  </main>
  <footer class="footer">
    <div class="footer-grid">
      <div class="footer-brand">
        <img src="../assets/images/logo.svg" alt="CyberHawks">
        <p>The cybersecurity club at the University of North Georgia. We compete, serve, and learn &mdash; building critical skills for national defense.</p>
        <p class="footer-secret">VHJ5IGhhcmRlcg==</p>
      </div>
      <div class="footer-col">
        <h3>Explore</h3>
        <a href="../learn/">Learn</a>
        <a href="../news/">News</a>
        <a href="../events/">Events</a>
        <a href="../activities/">Activities</a>
        <a href="https://ung.ctfd.io/" target="_blank" rel="noopener">Our CTF Platform</a>
      </div>
      <div class="footer-col">
        <h3>Club Info</h3>
        <a href="../governance/">Governance</a>
        <a href="../contributing/">Contributing</a>
        <a href="../meetings/">Meetings</a>
        <a href="../sponsors/">Sponsors</a>
        <a href="../events/fledgelings.html">Fledglings</a>
      </div>
      <div class="footer-col">
        <h3>Connect</h3>
        <a href="mailto:Cyberhawks@ung.edu">Email</a>
        <a href="https://discord.com/invite/bjZqcqc" target="_blank" rel="noopener">Discord</a>
        <a href="https://www.instagram.com/ung_cyberhawks/" target="_blank" rel="noopener">Instagram</a>
      </div>
    </div>
    <div class="footer-bottom">
      <p>A registered student organization at The University of North Georgia. This site is run by students and is not an official university website.</p>
      <p>&copy; 2026 CyberHawks &middot; University of North Georgia</p>
    </div>
  </footer>
  <button class="back-to-top" aria-label="Back to top">&#8593;</button>
</body>
</html>
"""


def index_html(years):
    """years: list of (year, [meeting dicts]) newest first."""
    accordions = []
    for i, (year, items) in enumerate(years):
        cards = "\n".join(
            f"""            <a class="minutes-item" href="{m['slug']}.html">
              <h3>{htmlmod.escape(m['title'])}</h3>
              <div class="minutes-date">{fmt_date(m['date'])}</div>
              <p>{pretty(m['description'])}</p>
            </a>"""
            for m in items)
        accordions.append(f"""      <details class="acc-item"{' open' if i == 0 else ''}>
        <summary class="acc-head">
          <span>{year}</span>
          {ARROW_SVG}
        </summary>
        <div class="acc-body">
          <div class="acc-inner">
{cards}
          </div>
        </div>
      </details>""")
    nav = "\n".join(
        f'        <a class="underline" href="../{href}">{label}</a>'
        for label, href in NAV_LINKS)
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="description" content="Past CyberHawks and joint leadership meeting minutes.">
  <title>Meetings · CyberHawks</title>
  <link rel="icon" href="../favicon.ico" sizes="any">
  <link rel="icon" type="image/png" sizes="32x32" href="../favicon-32.png">
  <link rel="apple-touch-icon" sizes="180x180" href="../favicon-180.png">
  <link rel="stylesheet" href="../assets/css/style.css?v=20261209">
  <script src="../assets/js/main.js?v=20261209" defer></script>
</head>
<body>
  <a class="skip-link" href="#main">Skip to content</a>
  <div class="progress-bar" aria-hidden="true"></div>
  <header>
    <div class="flex nav">
      <a class="brand" href="../">
        <img src="../assets/images/logo.svg" alt="CyberHawks">
        <h2>CyberHawks</h2>
      </a>
      <button class="nav-toggle" aria-label="Toggle menu" aria-expanded="false">
        <span></span><span></span><span></span>
      </button>
      <nav>
{nav}
      </nav>
    </div>
  </header>
  <main id="main">
<div class="content">
  <span class="kicker">Club records</span>
  <h1>Meetings</h1>
  <div class="page-body">
    <p>Below is a list of past meeting minutes, organized by year in reverse chronological order:</p>
  </div>
  <div class="accordion">
{chr(10).join(accordions)}
  </div>
</div>
  </main>
  <footer class="footer">
    <div class="footer-grid">
      <div class="footer-brand">
        <img src="../assets/images/logo.svg" alt="CyberHawks">
        <p>The cybersecurity club at the University of North Georgia. We compete, serve, and learn &mdash; building critical skills for national defense.</p>
        <p class="footer-secret">VHJ5IGhhcmRlcg==</p>
      </div>
      <div class="footer-col">
        <h3>Explore</h3>
        <a href="../learn/">Learn</a>
        <a href="../news/">News</a>
        <a href="../events/">Events</a>
        <a href="../activities/">Activities</a>
        <a href="https://ung.ctfd.io/" target="_blank" rel="noopener">Our CTF Platform</a>
      </div>
      <div class="footer-col">
        <h3>Club Info</h3>
        <a href="../governance/">Governance</a>
        <a href="../contributing/">Contributing</a>
        <a href="../meetings/">Meetings</a>
        <a href="../sponsors/">Sponsors</a>
        <a href="../events/fledgelings.html">Fledglings</a>
      </div>
      <div class="footer-col">
        <h3>Connect</h3>
        <a href="mailto:Cyberhawks@ung.edu">Email</a>
        <a href="https://discord.com/invite/bjZqcqc" target="_blank" rel="noopener">Discord</a>
        <a href="https://www.instagram.com/ung_cyberhawks/" target="_blank" rel="noopener">Instagram</a>
      </div>
    </div>
    <div class="footer-bottom">
      <p>A registered student organization at The University of North Georgia. This site is run by students and is not an official university website.</p>
      <p>&copy; 2026 CyberHawks &middot; University of North Georgia</p>
    </div>
  </footer>
  <button class="back-to-top" aria-label="Back to top">&#8593;</button>
</body>
</html>
"""


# ----------------------------------------------------------------------- main

def slugify(stem):
    return re.sub(r"-+", "-", re.sub(r"[^a-z0-9]+", "-", stem.lower())).strip("-")


def main():
    if not SRC.is_dir():
        sys.exit(f"error: {SRC} not found")
    meetings = []
    for path in sorted(SRC.glob("*.md")):
        stem = path.stem
        dm = re.match(r"^(\d{4})-(\d{1,2})-(\d{1,2})", stem)
        if not dm:
            print(f"warning: skipping {path.name} (no date in filename)")
            continue
        try:
            d = date(int(dm.group(1)), int(dm.group(2)), int(dm.group(3)))
        except ValueError:
            print(f"warning: skipping {path.name} (invalid date)")
            continue
        meta, body = parse_front_matter(path.read_text(encoding="utf-8"))
        meetings.append({
            "slug": slugify(stem),
            "date": d,
            "title": meta.get("title", stem),
            "description": meta.get("description", ""),
            "body": md_to_html(body),
        })

    meetings.sort(key=lambda m: m["date"], reverse=True)
    OUT.mkdir(exist_ok=True)

    # remove stale generated pages (keep index.html, which we rewrite anyway)
    for old in OUT.glob("*.html"):
        if old.name != "index.html":
            old.unlink()

    for m in meetings:
        title = m["title"]
        desc = f"{MONTHS[m['date'].month - 1]} {m['date'].day}, {m['date'].year}"
        meta_desc = m["description"] or f"Meeting minutes for {desc}."
        lead = (f'    <p class="meeting-desc">{pretty(m["description"])}</p>\n'
                if m["description"] else "")
        html_doc = page(title, desc, lead + m["body"], meta_desc)
        (OUT / f"{m['slug']}.html").write_text(html_doc, encoding="utf-8")

    # group by year, newest first
    years = []
    for m in meetings:
        if not years or years[-1][0] != m["date"].year:
            years.append((m["date"].year, []))
        years[-1][1].append(m)

    (OUT / "index.html").write_text(index_html(years), encoding="utf-8")
    print(f"built {len(meetings)} meeting pages + index "
          f"({len(years)} years: {', '.join(str(y) for y, _ in years)})")


if __name__ == "__main__":
    main()
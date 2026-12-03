#!/usr/bin/env python3
"""fetch_news.py: turn a list of article links into title + image + date cards.
AI GENERATED FETC SCRIPT
Usage:  python fetch_news.py [links.json] [out.json] [image_dir] [--refresh]
  links.json  list of URLs, or of {"url": "...", "title": "...", "image": "...", "published": "..."} overrides
  out.json    generated data your site reads (default _data/news.json)
  image_dir   where downloaded thumbnails are saved (default assets/images/news)

Each output item:
  url, domain (ung.edu), site (site name, or the domain), title, description,
  image (file name inside image_dir), published (YYYY-MM-DD or null)

Needs Python 3.8+. No third-party packages.
"""

import hashlib
import json
import re
import sys
import urllib.request
from datetime import datetime
from email.utils import parsedate_to_datetime
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin, urlparse

UA = "Mozilla/5.0 (compatible; LinkPreviewBot/1.0)"
MAX_IMAGE_BYTES = 5_000_000
TIMEOUT = 15

IMAGE_EXTENSIONS = {"image/jpeg": "jpg", "image/png": "png", "image/webp": "webp", "image/gif": "gif"}

# Tags that mean "published on". Checked first.
SPECIFIC_DATE_KEYS = [
    "article:published_time",
    "og:article:published_time",
    "datepublished",
    "pubdate",
    "publish-date",
    "parsely-pub-date",
]
# Generic date tags are often a template or last-edited date, so they are checked last.
GENERIC_DATE_KEYS = ["date", "dc.date", "dc.date.issued", "dcterms.date", "dcterms.created"]


VOID_TAGS = {"img", "br", "hr", "meta", "link", "input", "source", "area", "base", "col", "embed", "wbr"}


def find_caption(parser):
    """The first image caption that reads like a sentence (skips short credits like "Photo by A. Smith")."""
    for text in parser.captions:
        if len(text) >= 20 and len(text.split()) >= 4:
            return text
    return None


class PageParser(HTMLParser):
    """Collects meta tags, the <title>, JSON-LD blocks and the first <time datetime>."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.meta = {}
        self.title = None
        self.ld_blocks = []
        self.time_datetime = None
        self._in_title = False
        self._title_parts = []
        self._in_ld = False
        self._ld_parts = []
        self._skip = False
        self._in_h1 = False
        self.blocks = []  # one per <h1>: its text, and the page text that follows it
        self.captions = []  # text of every <figcaption> or element whose class contains "caption"
        self._cap_tag = None
        self._cap_depth = 0
        self._cap_parts = []

    def handle_starttag(self, tag, attrs):
        attrs = {k.lower(): (v or "") for k, v in attrs}
        if self._cap_tag:
            if tag == self._cap_tag:
                self._cap_depth += 1
        elif tag not in VOID_TAGS and (
            tag == "figcaption" or any("caption" in c for c in attrs.get("class", "").lower().split())
        ):
            self._cap_tag, self._cap_depth, self._cap_parts = tag, 1, []
        if tag in ("script", "style"):
            self._skip = True
        elif tag == "h1":
            self._in_h1 = True
            self.blocks.append({"h1": [], "after": []})
        if tag == "meta":
            key = (attrs.get("property") or attrs.get("name") or attrs.get("itemprop") or "").lower()
            if key and "content" in attrs and key not in self.meta:
                self.meta[key] = attrs["content"].strip()
        elif tag == "title" and self.title is None:
            self._in_title = True
        elif tag == "script" and "ld+json" in attrs.get("type", "").lower():
            self._in_ld = True
            self._ld_parts = []
        elif tag == "time" and self.time_datetime is None and attrs.get("datetime"):
            self.time_datetime = attrs["datetime"]

    def handle_endtag(self, tag):
        if self._cap_tag and tag == self._cap_tag:
            self._cap_depth -= 1
            if self._cap_depth == 0:
                text = re.sub(r"\s+", " ", "".join(self._cap_parts)).strip()
                if text:
                    self.captions.append(text)
                self._cap_tag = None
        if tag in ("script", "style"):
            self._skip = False
        elif tag == "h1":
            self._in_h1 = False
        if tag == "title" and self._in_title:
            self._in_title = False
            self.title = re.sub(r"\s+", " ", "".join(self._title_parts)).strip()
        elif tag == "script" and self._in_ld:
            self._in_ld = False
            self.ld_blocks.append("".join(self._ld_parts))

    def handle_data(self, data):
        if self._cap_tag and not self._skip:
            self._cap_parts.append(data)
        if self._in_title:
            self._title_parts.append(data)
        elif self._in_ld:
            self._ld_parts.append(data)
        elif self.blocks and not self._skip:
            self.blocks[-1]["h1" if self._in_h1 else "after"].append(data)


MONTHS = {m: i for i, m in enumerate(
    ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], start=1)}
TEXT_DATE = re.compile(
    r"\b(Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|June?|July?|Aug(?:ust)?|"
    r"Sep(?:t(?:ember)?)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)\.?\s+(\d{1,2})(?:st|nd|rd|th)?,?\s+(\d{4})\b")
TEXT_WINDOW = 400  # only look this far past the headline, so footers and body dates are ignored


def _words(text):
    return re.sub(r"\W+", " ", text).lower().strip()


def find_text_date(parser):
    """A date written as plain text just below the article headline, like "November 17, 2026".

    Pages can have several <h1> (a site logo, for example), so the one that matches the page
    title is tried first, then the rest in order.
    """
    title = _words(parser.meta.get("og:title") or parser.title or "")
    blocks = [b for b in parser.blocks if _words(" ".join(b["h1"]))]
    matching = [b for b in blocks if title and (_words(" ".join(b["h1"])) in title or title in _words(" ".join(b["h1"])))]
    for block in matching + [b for b in blocks if b not in matching]:
        text = re.sub(r"\s+", " ", " ".join(block["after"]))[:TEXT_WINDOW]
        match = TEXT_DATE.search(text)
        if match:
            month, day, year = MONTHS[match.group(1)[:3].lower()], int(match.group(2)), int(match.group(3))
            try:
                return datetime(year, month, day).date().isoformat()
            except ValueError:
                continue
    return None


def to_iso_date(value):
    """Turn a date string into YYYY-MM-DD, or None if it is not a date."""
    if not value:
        return None
    text = str(value).strip()
    match = re.match(r"^(\d{4})-(\d{2})-(\d{2})", text)
    if match:
        return "-".join(match.groups())
    try:
        return parsedate_to_datetime(text).date().isoformat()
    except (TypeError, ValueError):
        pass
    for fmt in ("%B %d, %Y", "%b %d, %Y", "%d %B %Y", "%d %b %Y", "%m/%d/%Y"):
        try:
            return datetime.strptime(text, fmt).date().isoformat()
        except ValueError:
            continue
    return None


def find_date_published(node):
    """Search parsed JSON-LD for a datePublished value."""
    if isinstance(node, dict):
        if isinstance(node.get("datePublished"), str):
            return node["datePublished"]
        node = list(node.values())
    if isinstance(node, list):
        for item in node:
            found = find_date_published(item)
            if found:
                return found
    return None


def find_published(parser):
    """Return (date, where it was found). Looks in the likeliest places first."""
    for key in SPECIFIC_DATE_KEYS:
        date = to_iso_date(parser.meta.get(key))
        if date:
            return date, f"meta {key}"
    for block in parser.ld_blocks:
        try:
            date = to_iso_date(find_date_published(json.loads(block)))
        except ValueError:
            continue
        if date:
            return date, "structured data"
    date = find_text_date(parser)
    if date:
        return date, "text under the headline"
    date = to_iso_date(parser.time_datetime)
    if date:
        return date, "time element"
    for key in GENERIC_DATE_KEYS:
        date = to_iso_date(parser.meta.get(key))
        if date:
            return date, f"meta {key}"
    return None, None


def http_get(url, accept):
    request = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": accept})
    return urllib.request.urlopen(request, timeout=TIMEOUT)


def read_page(url):
    with http_get(url, "text/html") as response:
        charset = response.headers.get_content_charset() or "utf-8"
        return response.read().decode(charset, errors="replace")


def save_image(image_url, page_url, image_dir):
    absolute = urljoin(page_url, image_url)
    with http_get(absolute, "image/*") as response:
        content_type = (response.headers.get("Content-Type") or "").split(";")[0].strip()
        if not content_type.startswith("image/"):
            raise ValueError(f"image not usable ({response.status} {content_type})")
        data = response.read(MAX_IMAGE_BYTES + 1)
    if len(data) > MAX_IMAGE_BYTES:
        raise ValueError("image too large")
    name = hashlib.sha1(absolute.encode()).hexdigest()[:12] + "." + IMAGE_EXTENSIONS.get(content_type, "img")
    image_dir.mkdir(parents=True, exist_ok=True)
    (image_dir / name).write_bytes(data)
    return name


def usable(previous, refresh):
    """Reuse an earlier result only if it worked and has the current fields."""
    return bool(previous) and not refresh and previous.get("title") != previous.get("url") and "domain" in previous and "date_source" in previous and "description_source" in previous


def preview(entry, previous, image_dir, refresh):
    override = {"url": entry} if isinstance(entry, str) else dict(entry)
    url = override.pop("url")
    if usable(previous, refresh):
        return {**previous, **override}

    domain = re.sub(r"^www\.", "", urlparse(url).hostname or "")
    out = {"url": url, "domain": domain, "site": domain, "title": None,
           "description": None, "image": None, "published": None, "date_source": None,
           "description_source": None}
    try:
        parser = PageParser()
        parser.feed(read_page(url))
        meta = parser.meta
        out["title"] = meta.get("og:title") or meta.get("twitter:title") or parser.title
        caption = find_caption(parser)
        if caption:
            out["description"], out["description_source"] = caption, "image caption"
        else:
            out["description"] = (meta.get("og:description") or meta.get("twitter:description")
                                  or meta.get("description"))
            out["description_source"] = "page description" if out["description"] else None
        print(f'  description from {out["description_source"] or "nowhere (none found)"}')
        out["site"] = meta.get("og:site_name") or domain
        out["published"], out["date_source"] = find_published(parser)
        if out["published"]:
            print(f'  date {out["published"]} (from {out["date_source"]})')
        else:
            print(f'  no publish date found for {url}; add "published": "YYYY-MM-DD" to its entry')
        image = meta.get("og:image") or meta.get("twitter:image")
        if image:
            try:
                out["image"] = save_image(image, url, image_dir)
            except Exception as error:  # noqa: BLE001 - a bad image should not lose the card
                print(f"  image skipped: {error}")
    except Exception as error:  # noqa: BLE001
        print(f"  could not read {url}: {error}")
    out["title"] = out["title"] or url  # never leave a card without a title
    merged = {**out, **override}
    if override.get("published"):
        merged["published"] = to_iso_date(override["published"]) or override["published"]
        merged["date_source"] = "set by hand"
    if override.get("description"):
        merged["description_source"] = "set by hand"
    return merged


def main(argv):
    refresh = "--refresh" in argv
    args = [a for a in argv if not a.startswith("--")]
    links_file, out_file, image_dir = (args + [None] * 3)[:3]
    links_file = Path(links_file or "news-links.json")
    out_file = Path(out_file or "_data/news.json")
    image_dir = Path(image_dir or "assets/images/news")

    links = json.loads(links_file.read_text(encoding="utf-8"))
    previous = json.loads(out_file.read_text(encoding="utf-8")) if out_file.exists() else []
    by_url = {item["url"]: item for item in previous}

    out_file.parent.mkdir(parents=True, exist_ok=True)
    results = []
    for entry in links:
        url = entry if isinstance(entry, str) else entry["url"]
        earlier = by_url.get(url)
        print(("cached  " if usable(earlier, refresh) else "fetch   ") + url)
        results.append(preview(entry, earlier, image_dir, refresh))

    out_file.write_text(json.dumps(results, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"wrote {len(results)} item(s) to {out_file}")


if __name__ == "__main__":
    main(sys.argv[1:])

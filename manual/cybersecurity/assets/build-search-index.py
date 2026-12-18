#!/usr/bin/env python3
"""Build offline navigation and full-text search from navigation.json."""
from html.parser import HTMLParser
from pathlib import Path
import json
import re

ROOT = Path(__file__).resolve().parents[1]


class Text(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts = []
        self.skip = 0

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style"):
            self.skip += 1

    def handle_endtag(self, tag):
        if tag in ("script", "style") and self.skip:
            self.skip -= 1

    def handle_data(self, data):
        if not self.skip:
            self.parts.append(data)


groups = json.loads((ROOT / "assets/navigation.json").read_text(encoding="utf-8"))
ordered = []
labels = {}
for section, items in groups:
    for href, label in items:
        if href in labels:
            raise SystemExit(f"Duplicate navigation destination: {href}")
        labels[href] = label
        ordered.append(href)

pages = {path.relative_to(ROOT).as_posix(): path for path in ROOT.rglob("*.html")}
missing = [href for href in ordered if href not in pages]
unlisted = sorted(set(pages) - set(ordered))
if missing or unlisted:
    raise SystemExit(f"Navigation/page mismatch; missing={missing}; unlisted={unlisted}")

items = []
for href in ordered:
    path = pages[href]
    source = path.read_text(encoding="utf-8")
    parser = Text()
    parser.feed(source)
    title_match = re.search(r"<title>(.*?)</title>", source, re.I | re.S)
    document_title = re.sub(r"\s+", " ", title_match.group(1)).strip() if title_match else path.stem
    items.append({
        "href": href,
        "title": labels[href],
        "documentTitle": document_title,
        "text": re.sub(r"\s+", " ", " ".join(parser.parts)).strip(),
    })

navigation = json.dumps(groups, ensure_ascii=False, separators=(",", ":"))
(ROOT / "assets/navigation-data.js").write_text(
    "window.DCSSF_NAVIGATION=" + navigation + ";\n", encoding="utf-8"
)
(ROOT / "assets/search-index.js").write_text(
    "window.DCSSF_SEARCH_INDEX=" + json.dumps(items, ensure_ascii=False) + ";\n",
    encoding="utf-8",
)
print(f"Built shared navigation and search index for {len(items)} pages")

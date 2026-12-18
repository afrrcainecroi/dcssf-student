#!/usr/bin/env python3
"""Build local navigation and full-text search for Manual II."""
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


def title(path):
    source = path.read_text(encoding="utf-8")
    match = re.search(r"<title>(.*?)</title>", source, re.I | re.S)
    return re.sub(r"\s+", " ", match.group(1)).strip() if match else path.stem


def extract(path):
    parser = Text()
    parser.feed(path.read_text(encoding="utf-8"))
    return re.sub(r"\s+", " ", " ".join(parser.parts)).strip()


def section(path):
    relative = path.relative_to(ROOT).as_posix()
    if relative.startswith("language/ars-examples/") or relative == "language/ars-examples.html":
        raise SystemExit("Generated ARS micro-examples belong to Professional Cybersecurity Manual: run labs/ars-examples/tools/render_manual.py")
    if relative == "index.html" or relative == "language/index.html":
        return "Inizio e linguaggio"
    if relative.startswith("language/"):
        return "Linguaggio ARS"
    if relative.startswith("mtfa/"):
        return "Guile e MTFA"
    return "ARS, configurazione e runtime"


def main():
    pages = sorted(ROOT.rglob("*.html"), key=lambda path: (path.name != "index.html", path.as_posix()))
    grouped = {}
    for path in pages:
        grouped.setdefault(section(path), []).append([path.relative_to(ROOT).as_posix(), title(path)])
    groups = [[name, grouped[name]] for name in ("Inizio e linguaggio", "Linguaggio ARS", "Esempi progressivi IPS e IDS", "ARS, configurazione e runtime", "Guile e MTFA") if name in grouped]
    items = []
    for group, links in groups:
        for href, label in links:
            if href.startswith("/") or ".." in Path(href).parts or not (ROOT / href).is_file():
                raise SystemExit(f"Invalid navigation destination: {href}")
            items.append({"href": href, "title": label, "text": extract(ROOT / href)})
    (ROOT / "assets/navigation.json").write_text(json.dumps(groups, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (ROOT / "assets/navigation-data.js").write_text("window.DCSSF_NAVIGATION=" + json.dumps(groups, ensure_ascii=False) + ";\n", encoding="utf-8")
    (ROOT / "assets/search-index.js").write_text("window.DCSSF_SEARCH_INDEX=" + json.dumps(items, ensure_ascii=False) + ";\n", encoding="utf-8")
    print(f"Built navigation and search index for {len(items)} pages")


if __name__ == "__main__":
    main()

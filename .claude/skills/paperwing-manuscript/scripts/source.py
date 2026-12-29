#!/usr/bin/env python3
"""source.py <wikisource host> <out.txt> <page title> [title...]: whole Wikisource pages as plain text.

The source texts a story file quotes (references/facts.md), e.g.:
  source.py zh.wikisource.org src/xiyouji.txt 西遊記/第001回 西遊記/第002回
Prints each page's length, or MISSING. A page that is only an index or a disambiguation comes out short: look at it."""
import re
import subprocess
import sys
import time
from html.parser import HTMLParser

VOID = ("br", "img", "hr", "link", "meta", "input", "wbr")
HIDE = ("mw-editsection", "noprint", "reference-text", "navbox", "ws-noexport", "headertemplate")


class Text(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.out, self.skip = [], 0

    def handle_starttag(self, tag, attrs):
        cls = dict(attrs).get("class") or ""
        if self.skip or tag in ("style", "script") or any(h in cls for h in HIDE):
            self.skip += tag not in VOID
        elif tag in ("p", "div", "br", "li", "h1", "h2", "h3", "h4", "tr", "dd"):
            self.out.append("\n")

    def handle_endtag(self, tag):
        if self.skip and tag not in VOID:
            self.skip -= 1
        elif tag in ("p", "div", "li", "h2", "h3"):
            self.out.append("\n")

    def handle_data(self, data):
        if not self.skip:
            self.out.append(data)


def get(host, title):
    for wait in (4, 8, 12):
        r = subprocess.run(["curl", "-s", "-L", "-m", "40", "-G", f"https://{host}/w/index.php", "--data-urlencode",
                            f"title={title}", "--data-urlencode", "action=render", "-w", "\n%{http_code}"],
                           capture_output=True).stdout.decode("utf8", "replace")
        body, code = r.rsplit("\n", 1)
        if code == "200":
            p = Text()
            p.feed(body)
            return re.sub(r"\n[ \t\u3000]*(\n[ \t\u3000]*)+", "\n\n", "".join(p.out)).strip()
        if code == "404":
            return None
        time.sleep(wait)
    return None


def main():
    host, out, *titles = sys.argv[1:]
    pages = []
    for title in titles:
        text = get(host, title)
        print(title, len(text) if text else "MISSING")
        if text:
            pages.append(f"===== {host} : {title} =====\n\n{text}\n")
    if pages:
        open(out, "w", encoding="utf-8").write("\n".join(pages))


if __name__ == "__main__":
    main()

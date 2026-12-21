"""Check static asset links, saved rankings and the example map without network access."""
import hashlib
import json
import re
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit

SITE = Path(__file__).resolve().parents[1] / "docs"


class Page(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ids = set()
        self.references = set()

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        assert tag not in {"form", "iframe", "object", "base", "embed"}
        assert not any(key.startswith("on") for key in attrs)
        if "id" in attrs:
            assert attrs["id"] not in self.ids
            self.ids.add(attrs["id"])
        if tag == "script":
            assert attrs.get("src") in {"landscape.js", "demo.js"}
        for name in ("aria-controls", "aria-labelledby", "aria-describedby"):
            self.references.update(attrs.get(name, "").split())
        for key in ("src", "href"):
            if key not in attrs:
                continue
            url = urlsplit(attrs[key])
            if url.scheme or url.netloc:
                assert tag == "a"
                assert url.scheme == "https" or url.hostname == "127.0.0.1"
            elif url.path:
                assert (SITE / url.path).is_file(), url.path
            elif url.fragment:
                self.references.add(url.fragment)


for path in SITE.glob("*.html"):
    page = Page()
    html = path.read_text()
    page.feed(html)
    page.close()
    assert page.references <= page.ids
    assert "connect-src 'none'" in html
assert (SITE / ".nojekyll").is_file()
assert hashlib.sha256((SITE / "figure-4.png").read_bytes()).hexdigest() == (
    "7d42bd20b158fa5d72b228c884e00977cbe7832f14989b5551e3ba4e9a86889f"
)
source = (SITE / "index.html").read_text()
lists = re.findall(r'<ol class="ranking">(.*?)</ol>', source, re.S)
assert [text.count("<li>") for text in lists] == [6, 10]
data = (SITE / "landscape.js").read_text()
journals = json.loads(data.split("journals: ")[1].split(",\n")[0])
bins = json.loads(data.split("bins: ")[1].split("\n};")[0])
assert len({(b[0], b[1]) for b in bins}) == len(bins) == 511
assert sum(b[2] for b in bins) == 2358312
example = next(b for b in bins if b[:2] == [18, 11])
assert example[2] == 3711
assert [(journals[i], n) for i, n in example[4]] == [
    ("BMC_Bioinformatics", 523), ("Nucleic_Acids_Res", 479),
    ("PLoS_One", 406), ("Bioinformatics", 236), ("BMC_Genomics", 195),
]
print("Local assets, paper and journal ranks, 511 squares and Figure 4 counts verified.")

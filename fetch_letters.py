"""Fill in the shareholder letters on your own machine.

The public copy of The Berkshire Record does not carry the letters. For each passage it holds a search entry, the
opening sentence or two, and a link. This script downloads the letters yourself, from berkshirehathaway.com, and
puts each passage's full text into your local copy, so the local site and the MCP connector work with the whole
text. Nothing is uploaded anywhere. The letters are copyright Warren E. Buffett: keep the filled copy for your own
reading and do not republish it.

    python fetch_letters.py            download (about 50 files, one a second), fill, report
    python fetch_letters.py --dry-run  report what would be filled, change nothing

Letters from 2000 on are PDF files and need one package:  pip install pypdf
Downloads are kept in .letters-cache/ so a second run is quick. Passages that cannot be matched with confidence
stay as excerpts; so do the 1971 to 1976 letters and Munger's Wesco letters, which Berkshire does not host.
"""
import html, json, pathlib, re, sys, time, urllib.parse, urllib.request

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "mcp"))
from server import tokenize               # the tokenizer the search uses; the shipped word counts were made with it

CHUNKS = HERE / "corpus" / "chunks.jsonl.txt"
PAGE = HERE / "index.html"
CACHE = HERE / ".letters-cache"
HOSTS = ("https://www.berkshirehathaway.com/", "https://berkshirehathaway.com/")
DRY = "--dry-run" in sys.argv


def download(url):
    CACHE.mkdir(exist_ok=True)
    path = CACHE / re.sub(r"[^A-Za-z0-9._-]", "_", url.split("//", 1)[1])
    if not path.exists():
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (personal reading copy)"})
        path.write_bytes(urllib.request.urlopen(req, timeout=60).read())
        time.sleep(1)                     # one request a second: be a polite reader
    return path


class NeedsPdf(Exception):
    pass


def readings(url, seen=None):
    """Every way of reading one letter, best guess first: the caller keeps the reading that matches the index."""
    seen = set() if seen is None else seen
    if url in seen:                       # two pages that point at each other must not send us round for ever
        return
    seen.add(url)
    data = download(url).read_bytes()
    if data[:5] == b"%PDF-":
        try:
            from pypdf import PdfReader
        except ImportError:
            raise NeedsPdf()
        pages = PdfReader(str(download(url))).pages
        yield "\n".join((pg.extract_text() or "") for pg in pages)
        yield "\n".join((pg.extract_text(extraction_mode="layout") or "") for pg in pages)   # some years space out letters otherwise
        return
    utf8 = data[:3] == b"\xef\xbb\xbf" or re.search(rb"charset\s*=\s*[\"']?utf-?8", data[:4000], re.I)
    raw = data.decode("utf-8", "replace") if utf8 else data.decode("cp1252", "replace")
    body = re.sub(r"(?is)<!--.*?-->|<(script|style)\b.*?</\1>", " ", raw)
    body = re.sub(r"(?i)<(br|/p|/div|/tr|/h\d|/pre|/title)[^>]*>", "\n", body)
    yield html.unescape(re.sub(r"<[^>]+>", "", body))
    if len(raw) < 6000:                   # 1998 to 2003: a short note that points to the letter as a web page and as a PDF
        links = re.findall(r'(?i)href="([^"#?]+\.(?:html?|pdf))"', raw)
        for link in sorted(set(links), key=lambda l: l.lower().endswith(".pdf")):
            target = urllib.parse.urljoin(url, link)
            if target.startswith(HOSTS):                        # never leave Berkshire's own site
                yield from readings(target, seen)


def squash(text):
    """Letters and digits only, lower case, plus where each kept character sits in the original."""
    out, pos = [], []
    for i, ch in enumerate(text):
        c = ch.lower()
        if ("a" <= c <= "z") or ("0" <= c <= "9"):
            out.append(c); pos.append(i)
    return "".join(out), pos


def tidy(text):
    paras = [" ".join(p.split()) for p in re.split(r"\n\s*\n", text)]
    return "\n\n".join(p for p in paras if p)


def bag(title, text):
    tf = {}
    for t in tokenize(title + " " + text):
        tf[t] = tf.get(t, 0) + 1
    return tf


def same_words(a, b):
    """Share of the larger bag that the two bags have in common: 1.0 means the same words the same number of times."""
    common = sum(min(n, b.get(t, 0)) for t, n in a.items())
    return common / max(1, max(sum(a.values()), sum(b.values())))


with open(CHUNKS, encoding="utf-8", newline="\n") as f:
    rows = [json.loads(l) for l in f if l.strip()]
by_doc = {}
for r in rows:
    if r.get("excerpt") and str(r.get("url", "")).startswith(HOSTS):
        by_doc.setdefault(r["doc"], []).append(r)
if not by_doc:
    sys.exit("Nothing to fill: no excerpt passages that link to berkshirehathaway.com.")

def match(text, ps):
    """Cut one reading of a letter into the passages the index describes. Returns {position in ps: full text}."""
    flat, pos = squash(text)
    starts, at = [], 0
    for r in ps:                          # the excerpt is the opening of the passage: find where each one starts
        key = squash(r["text"].rstrip(" …"))[0]
        hit = -1
        for n in (60, 36, 24):
            if len(key) >= n or n == 24:
                hit = flat.find(key[:n], at)
                if hit >= 0:
                    break
        starts.append(hit)
        if hit >= 0:
            at = hit + 1
    got = {}
    for i, r in enumerate(ps):
        nxt = starts[i + 1] if i + 1 < len(ps) else len(flat)
        if starts[i] < 0 or nxt < 0 or nxt <= starts[i]:
            continue
        end = pos[nxt] if nxt < len(pos) else len(text)
        body = tidy(text[pos[starts[i]]:end])
        if same_words(bag(r.get("title", ""), body), r["tf"]) >= 0.9:   # otherwise it is not the passage the index describes
            got[i] = body
    return got


filled = left = 0
need_pdf = []
for doc, ps in by_doc.items():
    best = {}
    try:
        for text in readings(ps[0]["url"]):
            got = match(text, ps)
            if len(got) > len(best):
                best = got
            if len(best) == len(ps):
                break
    except NeedsPdf:
        if not best:
            need_pdf.append(doc)
    except Exception as e:                # report and carry on with the other letters
        print("%-20s could not read: %s" % (doc, e))
    if not DRY:
        for i, body in best.items():
            ps[i]["text"] = body
            for k in ("excerpt", "tf", "len"):
                ps[i].pop(k, None)
    filled += len(best); left += len(ps) - len(best)
    print("%-20s %3d of %3d passages" % (doc, len(best), len(ps)))

if need_pdf:
    print("\n%d letters are PDF files and were skipped. Run:  pip install pypdf   then run this again." % len(need_pdf))
print("\n%s %d passages; %d stay as excerpts." % ("Would fill" if DRY else "Filled", filled, left))
if DRY or not filled:
    sys.exit(0)

with open(CHUNKS, "w", encoding="utf-8", newline="\n") as f:
    for r in rows:
        f.write(json.dumps(r, ensure_ascii=False, separators=(",", ":")) + "\n")

# tell the page: a kind whose passages are now mostly whole is no longer described as excerpts
page = PAGE.read_text(encoding="utf-8")
m = re.search(r"const EDITION = (\{.*?\});", page)
if m:
    ed = json.loads(m.group(1))
    still = []
    for k in ed.get("excerpts", []):
        of_kind = [r for r in rows if r["kind"] == k]
        if sum(1 for r in of_kind if r.get("excerpt")) > 0.1 * len(of_kind):
            still.append(k)
    ed["excerpts"] = still
    PAGE.write_text(page[:m.start(1)] + json.dumps(ed) + page[m.end(1):], encoding="utf-8", newline="\n")
print("Your local copy now holds the text. Serve it with:  python -m http.server 8792")
print("This copy is for your own reading. Please do not publish it.")

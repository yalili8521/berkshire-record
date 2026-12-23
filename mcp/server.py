"""The Berkshire Record as an MCP server: the same corpus search and wiki pages the book uses, for any AI app
that speaks the Model Context Protocol (Claude Desktop, Claude Code, Cursor, Cherry Studio, and others).

    python server.py            (stdio transport; no packages to install, Python 3.9+)

Tools
    search_buffett_corpus   search over the public passages (letters, Munger's Wesco letters, compiled wiki pages
                            and, where the copy holds them, talks, essays, interviews, meeting notes). mode "bm25"
                            (the default) needs nothing; "dense" and "hybrid" need the vector store (README, rag/)
    read_wiki_page          one compiled wiki page, whole
    buffett_voice_guide     the guide to his principles and manner, and the citing rules the book answers by
Prompt
    answer_from_the_record  a ready prompt: guide, rules, and the question

It reads ../corpus/chunks.public.jsonl (or ../corpus/chunks.jsonl.txt in a packaged copy) and ../buffett-distilled.md. Private material never ships in that file.
"""
import json, math, pathlib, re, sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent
VERSION = "0.1.0"

# ---------- corpus and search: a port of ../search.js, kept in step with it ----------
STOP = set(("a an and are as at be but by for from has have he her his i if in into is it its of on or our she so "
            "that the their them they this to was we were what when which who will with would you your not no do "
            "does did can could should about than then there these those been being am over under up down out very "
            "just also more most such only own same too").split())

def stem(w):
    if len(w) <= 4 or w.endswith("ss"):   # kept in step with search.js
        return w
    m = re.search(r"(ingly|edly|ies|ing|ed|ly|es|s)$", w)
    if not m:
        return w
    return w[:m.start()] + ("y" if m.group(1) == "ies" else "")

def tokenize(text):
    out = []
    for w in re.split(r"[^a-z0-9']+", str(text).lower()):
        if not w or w in STOP:
            continue
        t = stem(re.sub(r"'s$", "", w).replace("'", ""))
        if len(t) > 1:
            out.append(t)
    return out

class Index:
    def __init__(self, chunks):
        self.chunks = chunks
        self.n = len(chunks)
        self.len = []
        self.postings = {}
        df = {}
        total = 0
        for i, c in enumerate(chunks):
            if c.get("tf"):               # an excerpt-only passage ships its word counts from the full text
                tf, n = c["tf"], c.get("len", 0)
            else:
                toks = tokenize(c.get("title", "") + " " + c.get("text", ""))
                tf, n = {}, len(toks)
                for t in toks:
                    tf[t] = tf.get(t, 0) + 1
            for t, f in tf.items():
                df[t] = df.get(t, 0) + 1
                self.postings.setdefault(t, []).append((i, f))
            self.len.append(n)
            total += n
        self.avg = total / max(1, self.n)
        self.idf = {t: math.log(1 + (self.n - d + 0.5) / (d + 0.5)) for t, d in df.items()}
        self.by_id = {c["id"]: c for c in chunks}
        self.pos = {c["id"]: i for i, c in enumerate(chunks)}
        self.by_doc = {}
        for c in chunks:
            self.by_doc.setdefault(c["doc"], []).append(c)

    def rank(self, query, year_from=None, year_to=None, kind=None):
        """Every passage that matches, as (score, position) best first, before the per-document limits of pick()."""
        k1, b = 1.4, 0.75
        scores = {}
        for t in set(tokenize(query)):
            p = self.postings.get(t)
            if not p:
                continue
            w = self.idf[t]
            for i, f in p:
                scores[i] = scores.get(i, 0.0) + w * (f * (k1 + 1)) / (f + k1 * (1 - b + b * self.len[i] / self.avg))
        hits = []
        for i, s in scores.items():
            c = self.chunks[i]
            if year_from is not None and not (isinstance(c.get("year"), int) and c["year"] >= year_from):
                continue
            if year_to is not None and not (isinstance(c.get("year"), int) and c["year"] <= year_to):
                continue
            if kind and c.get("kind") != kind:
                continue
            bonus = 1.15 if c.get("kind") in ("letter", "talk", "essay") else 1.05 if c.get("kind") == "timeline" else 1.0
            hits.append((s * bonus, i))
        hits.sort(key=lambda h: -h[0])
        return hits

    def keep(self, chunk, year_from=None, year_to=None, kind=None):
        """The same filters rank() applies, for rankings that come from elsewhere (the vector store)."""
        if year_from is not None and not (isinstance(chunk.get("year"), int) and chunk["year"] >= year_from):
            return False
        if year_to is not None and not (isinstance(chunk.get("year"), int) and chunk["year"] <= year_to):
            return False
        return not kind or chunk.get("kind") == kind

    def pick(self, hits, limit=6, kind=None):
        """From a ranking, at most two passages per document and, unless a kind is asked for, at most half wiki."""
        per_doc, out, n_wiki = {}, [], 0
        max_wiki = float("inf") if kind else math.ceil(limit / 2)
        for s, i in hits:
            c = self.chunks[i]
            if per_doc.get(c["doc"], 0) >= 2:
                continue
            if c.get("kind") == "wiki":
                if n_wiki >= max_wiki:
                    continue
                n_wiki += 1
            per_doc[c["doc"]] = per_doc.get(c["doc"], 0) + 1
            out.append((round(s, 2), c))
            if len(out) >= limit:
                break
        return out

    def search(self, query, limit=6, year_from=None, year_to=None, kind=None):
        return self.pick(self.rank(query, year_from, year_to, kind), limit, kind)

def corpus_file():
    path = ROOT / "corpus" / "chunks.public.jsonl"
    if not path.exists():                 # a packaged copy of the book carries the passages under this name
        path = ROOT / "corpus" / "chunks.jsonl.txt"
    return path

_index = None
def index():
    global _index
    if _index is None:
        path = corpus_file()
        with open(path, encoding="utf-8", newline="\n") as f:   # split on \n only: passages hold other line-break characters
            _index = Index([json.loads(line) for line in f if line.strip()])
    return _index

def passage(c, score=None, cap=1800):
    out = {"id": c["id"], "kind": c.get("kind"), "title": c.get("title"), "year": c.get("year"), "text": c.get("text", "")[:cap]}
    if score is not None:
        out["score"] = score
    if c.get("excerpt"):                  # only the opening of the passage is in this copy
        out["excerpt"] = True
        out["full_text_at"] = c.get("url")
    return out

RULES = """How to answer from this record
- Search first, in English, two or three times with different keywords; read what comes back and build the answer from it.
- Cite every passage you rely on by its id in double square brackets right after the sentence it supports, like [[letter-1988#12]]. Use only ids the tools returned.
- Kinds: letter, talk, essay and interview are Warren Buffett's own words and may be quoted. notes are third-party notes of what he said and may be paraphrase; say so when you lean on one. munger passages are Charlie Munger's letters to Wesco shareholders; attribute them to Munger, never to Buffett. wiki passages were compiled by a model from the documents; cite them for sequence and numbers, never put a wiki sentence in quotation marks as his.
- A passage marked excerpt: true is only the opening sentence or two; the copy you are reading holds an index of the letters, not their text (run fetch_letters.py to fill them in on your own machine). Quote only words that are in the excerpt, cite the id as usual, point the reader to full_text_at for the rest, and take the substance and the figures from the wiki pages.
- Never invent a quote. If the record has nothing on the question, say so and reason from the principles he did state.
- The record ends in 2025. Do not present anything as his view of later events.
- Warren Buffett died on December 1, 2026. You are not him and you never write as him: use the third person and the past tense, and keep his words inside quotation marks.
- This is not personal investment advice: never tell the reader to buy or sell a particular security."""

def voice_guide():
    try:
        kb = (ROOT / "buffett-distilled.md").read_text(encoding="utf-8")
    except OSError:
        kb = "(voice guide file not found)"
    return kb + "\n\n" + RULES

TOOLS = [
    {"name": "search_buffett_corpus",
     "description": "Full-text search over this copy of the record: Warren Buffett's shareholder letters (1971 to 2024 and the 2025 Thanksgiving letter), Charlie Munger's Wesco letters, compiled wiki pages and, where the copy holds them, talks, Fortune essays, interviews and meeting notes. Use English keywords: company names, people, years, concepts. Returns the best passages with ids to cite as [[id]]. Pass kind 'letter' for his exact words.",
     "inputSchema": {"type": "object", "properties": {
         "query": {"type": "string", "description": "English keywords or a short phrase"},
         "year_from": {"type": "integer", "description": "Optional. Only passages from this year on"},
         "year_to": {"type": "integer", "description": "Optional. Only passages up to this year"},
         "kind": {"type": "string", "description": "Optional. One of letter, talk, essay, interview, notes, munger, wiki; a copy may hold only some of these"},
         "mode": {"type": "string", "enum": ["bm25", "dense", "hybrid"], "description": "Optional. bm25 (default): keyword search, no setup. dense: embedding search in the pgvector store. hybrid: both, merged by reciprocal rank fusion. dense and hybrid need the vector store built (see README)"}},
         "required": ["query"]}},
    {"name": "read_wiki_page",
     "description": "Return one compiled wiki page whole, as passages with ids. Pages exist for companies, people, ideas, decisions and syntheses (for example 'coca-cola', 'charlie-munger', 'float', '1988-coca-cola-purchase', 'decisions-in-order', 'overview'). Compiled by a model from the documents: cite for sequence and numbers, never quote as his words.",
     "inputSchema": {"type": "object", "properties": {"slug": {"type": "string", "description": "The page slug"}}, "required": ["slug"]}},
    {"name": "buffett_voice_guide",
     "description": "Return the guide (his principles and manner, distilled from the record) and the citing rules. Read it once before answering from the record.",
     "inputSchema": {"type": "object", "properties": {}}},
]

def call_tool(name, args):
    idx = index()
    if name == "search_buffett_corpus":
        q = str(args.get("query", ""))[:300]
        if not q.strip():
            return {"results": [], "note": "empty query"}
        yf, yt, kind = args.get("year_from"), args.get("year_to"), args.get("kind")
        yf, yt = (yf if isinstance(yf, int) else None), (yt if isinstance(yt, int) else None)
        kind = kind if isinstance(kind, str) and kind else None
        mode = args.get("mode") or "bm25"
        if mode == "bm25":
            hits = idx.search(q, 6, yf, yt, kind)
            return {"results": [passage(c, s) for s, c in hits]}
        if mode not in ("dense", "hybrid"):
            return {"error": "mode must be bm25, dense or hybrid"}
        try:
            sys.path.insert(0, str(ROOT))
            from rag import retrieve      # imported only here, so bm25 needs no packages
            ranked = retrieve.ranked(idx, corpus_file(), q, mode, year_from=yf, year_to=yt, kind=kind)
        except Exception as e:            # the packages, the store or a stale build: say which, and that bm25 still works
            return {"error": "%s search is not available: %s. Build the vector store (README, Vector search) or use mode bm25." % (mode, e)}
        return {"mode": mode, "results": [passage(c, s) for s, c in idx.pick(ranked, 6, kind)]}
    if name == "read_wiki_page":
        slug = re.sub(r"^\[\[|\]\]$", "", str(args.get("slug", "")).strip().lower())
        cs = idx.by_doc.get(slug)
        if not cs or cs[0].get("kind") != "wiki":
            near = sorted({c["doc"] for c in idx.chunks if c.get("kind") == "wiki" and (slug in c["doc"] or c["doc"] in slug or slug in c.get("title", "").lower())})[:8]
            return {"error": "no wiki page with slug '" + slug + "'", "similar_slugs": near}
        return {"slug": slug, "title": cs[0].get("title"), "passages": [passage(c, cap=4000) for c in cs]}
    if name == "buffett_voice_guide":
        return {"guide": voice_guide()}
    raise KeyError(name)

PROMPTS = [{"name": "answer_from_the_record", "description": "Answer a question from Warren Buffett's record, in the third person, with citations.",
            "arguments": [{"name": "question", "description": "The question to put to the record", "required": True}]}]

# ---------- JSON-RPC over stdio ----------
def reply(mid, result=None, error=None):
    msg = {"jsonrpc": "2.0", "id": mid}
    if error is not None:
        msg["error"] = error
    else:
        msg["result"] = result
    sys.stdout.write(json.dumps(msg, ensure_ascii=False) + "\n")
    sys.stdout.flush()

def handle(msg):
    method, mid, params = msg.get("method"), msg.get("id"), msg.get("params") or {}
    if mid is None:                       # a notification: nothing to answer
        return
    if method == "initialize":
        reply(mid, {"protocolVersion": params.get("protocolVersion") or "2024-11-05",
                    "capabilities": {"tools": {}, "prompts": {}},
                    "serverInfo": {"name": "berkshire-record", "version": VERSION},
                    "instructions": "Search Warren Buffett's public record and answer from it in the third person with [[id]] citations. Call buffett_voice_guide once for the guide and the rules."})
    elif method == "ping":
        reply(mid, {})
    elif method == "tools/list":
        reply(mid, {"tools": TOOLS})
    elif method == "tools/call":
        try:
            out = call_tool(params.get("name"), params.get("arguments") or {})
            reply(mid, {"content": [{"type": "text", "text": json.dumps(out, ensure_ascii=False)}], "isError": bool(isinstance(out, dict) and out.get("error"))})
        except KeyError:
            reply(mid, error={"code": -32602, "message": "unknown tool: " + str(params.get("name"))})
        except Exception as e:            # report, do not crash the session
            reply(mid, {"content": [{"type": "text", "text": "tool failed: " + str(e)}], "isError": True})
    elif method == "prompts/list":
        reply(mid, {"prompts": PROMPTS})
    elif method == "prompts/get":
        if params.get("name") != "answer_from_the_record":
            reply(mid, error={"code": -32602, "message": "unknown prompt"})
        else:
            q = str((params.get("arguments") or {}).get("question", "")).strip()
            text = voice_guide() + "\n\n---\n\nUse the search_buffett_corpus and read_wiki_page tools, then answer this question from the record, in the third person, with citations:\n\n" + q
            reply(mid, {"description": "Answer from the record", "messages": [{"role": "user", "content": {"type": "text", "text": text}}]})
    elif method in ("resources/list", "resources/templates/list"):
        reply(mid, {"resources": []} if method == "resources/list" else {"resourceTemplates": []})
    else:
        reply(mid, error={"code": -32601, "message": "method not found: " + str(method)})

def cli(argv):
    """Plain command-line use, for an agent that can run a command but cannot add an MCP server."""
    import argparse
    ap = argparse.ArgumentParser(description="Search The Berkshire Record from the command line. With no arguments this file runs as an MCP server.")
    ap.add_argument("--search", metavar="KEYWORDS", help="English keywords; prints the best passages as JSON")
    ap.add_argument("--kind", help="with --search: letter, munger or wiki (and talk, essay, interview, notes where the copy holds them)")
    ap.add_argument("--year-from", type=int, help="with --search: only passages from this year on")
    ap.add_argument("--year-to", type=int, help="with --search: only passages up to this year")
    ap.add_argument("--mode", choices=["bm25", "dense", "hybrid"], default="bm25", help="with --search: bm25 (default), or dense / hybrid once the vector store is built")
    ap.add_argument("--page", metavar="SLUG", help="print one wiki page whole, for example coca-cola")
    ap.add_argument("--guide", action="store_true", help="print the guide and the rules for answering")
    a = ap.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8")
    if a.guide:
        print(voice_guide())
    elif a.page:
        print(json.dumps(call_tool("read_wiki_page", {"slug": a.page}), ensure_ascii=False, indent=1))
    elif a.search:
        print(json.dumps(call_tool("search_buffett_corpus", {"query": a.search, "kind": a.kind, "year_from": a.year_from, "year_to": a.year_to, "mode": a.mode}), ensure_ascii=False, indent=1))
    else:
        ap.print_help()

def main():
    if len(sys.argv) > 1:
        return cli(sys.argv[1:])
    sys.stdin.reconfigure(encoding="utf-8")
    sys.stdout.reconfigure(encoding="utf-8", newline="\n")
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except ValueError:
            continue
        for m in (msg if isinstance(msg, list) else [msg]):
            handle(m)

if __name__ == "__main__":
    main()

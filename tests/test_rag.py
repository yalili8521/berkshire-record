"""Tests for rag/: fusion, filters and store SQL without any service, then, if the vector store is up and built
from this corpus, dense and hybrid search end to end through the MCP server.

    python tests/test_rag.py
"""
import json, pathlib, subprocess, sys

here = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(here)); sys.path.insert(0, str(here / "mcp"))
import server                                   # noqa: E402
from rag import retrieve, store                 # noqa: E402

fails = []
def check(name, ok, detail=""):
    print(("ok   " if ok else "FAIL ") + name + (" | " + detail if detail else ""))
    if not ok: fails.append(name)

# fusion: a passage high in both lists beats one that tops only one; scores are sums of 1/(K + rank)
fused = retrieve.rrf([[1, 2, 3], [2, 4, 1]])
check("rrf order", [i for _, i in fused] == [2, 1, 4, 3], str(fused))
check("rrf score", abs(fused[0][0] - (1 / 62 + 1 / 61)) < 1e-12)
check("rrf one list keeps its order", [i for _, i in retrieve.rrf([[5, 3, 9]])] == [5, 3, 9])
check("rrf empty", retrieve.rrf([[], []]) == [])

# the store's WHERE clause carries the same three filters as the BM25 index
w, p = store.where(year_from=1977, year_to=1990, kind="letter")
check("where clause", w == " WHERE kind = :kind AND year >= :yf AND year <= :yt" and p == {"kind": "letter", "yf": 1977, "yt": 1990}, w)
check("no filters", store.where() == ("", {}))
check("vector literal", store.vec([0.5, -1.0]) == "[0.5000000,-1.0000000]")

# rank() + pick() reproduce search() exactly, so the refactor did not move a single result
idx = server.index()
for q, kw in [("Coca-Cola purchase 1988 franchise", {}), ("Mr. Market", {"kind": "letter", "year_to": 1990}), ("insurance float cost", {"year_from": 2000})]:
    a = [(s, c["id"]) for s, c in idx.search(q, 6, **kw)]
    b = [(s, c["id"]) for s, c in idx.pick(idx.rank(q, **kw), 6, kw.get("kind"))]
    check("rank+pick == search: " + q, a == b)
check("keep() filters like rank()", all(idx.keep(idx.chunks[i], year_to=1990, kind="letter") for _, i in idx.rank("float", year_to=1990, kind="letter")))

# the MCP server: an unknown mode is refused, bm25 output is unchanged (no extra keys)
def call(args):
    p = subprocess.run([sys.executable, str(here / "mcp" / "server.py")], input="\n".join(json.dumps(m) for m in [
        {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2024-11-05", "capabilities": {}, "clientInfo": {"name": "t", "version": "0"}}},
        {"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {"name": "search_buffett_corpus", "arguments": args}}]) + "\n",
        capture_output=True, text=True, encoding="utf-8", timeout=600)
    return json.loads(json.loads(p.stdout.splitlines()[1])["result"]["content"][0]["text"])
r = call({"query": "float", "mode": "cosine"})
check("unknown mode refused", "error" in r, r.get("error", ""))
r = call({"query": "float"})
check("bm25 response unchanged", set(r) == {"results"} and len(r["results"]) == 6)

# end to end, only when the store is reachable and was built from this corpus file. The local PGlite server takes
# one client at a time, so this connection is closed before each MCP server run and opened again after.
try:
    c = store.connect()
    retrieve.check_fresh(c, server.corpus_file())
    c.close()
    live = True
except Exception as e:
    live = False
    print("skip live tests: " + str(e).splitlines()[0][:160])
if live:
    for mode in ("dense", "hybrid"):
        r = call({"query": "Why did Berkshire buy See's Candies?", "mode": mode})
        ids = [x["id"] for x in r.get("results", [])]
        check(mode + " via MCP", r.get("mode") == mode and len(ids) == 6, ", ".join(ids) or r.get("error", ""))
        r = call({"query": "Mr. Market parable", "mode": mode, "kind": "letter", "year_to": 1990})
        check(mode + " filters", r.get("results") and all(x["kind"] == "letter" and x["year"] <= 1990 for x in r["results"]))
    c = store.connect()
    probe = [1.0] + [0.0] * 383
    hnsw = [pid for _, pid in store.search(c, probe, 100, kind="letter")]
    exact = [pid for _, pid in store.search(c, probe, 100, kind="letter", exact=True)]
    check("filtered index search returns all 100 rows", len(hnsw) == 100 and len(exact) == 100, "%d and %d" % (len(hnsw), len(exact)))
    store.search(c, probe, 100, kind="letter")      # leaves the session settings of an index search in place
    plan = " ".join(r[0] for r in c.run("EXPLAIN SELECT id FROM %s WHERE kind = 'letter' ORDER BY embedding <=> CAST('%s' AS vector) LIMIT 100" % (store.TABLE, store.vec(probe))))
    check("a filtered top-100 query uses the HNSW index", "%s_hnsw" % store.TABLE in plan)
    tuples = c.run("SELECT reltuples FROM pg_class WHERE relname = :t", t=store.TABLE)[0][0]
    rows = c.run("SELECT count(*) FROM %s" % store.TABLE)[0][0]
    check("table statistics are current", tuples == rows, "planner thinks %s rows, table has %s" % (tuples, rows))
    c.close()

print("all passed" if not fails else "FAILED: " + ", ".join(fails))
sys.exit(1 if fails else 0)

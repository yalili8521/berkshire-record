"""Not pre-registered (added after run 2 missed bar P4): how much of an exact scan's top 10 the HNSW index finds at
several ef_search values, letters only, over the 100 evaluation questions.

    python eval/hnsw_ef_sweep.py       (from the repository root, store up; writes eval/hnsw-ef-sweep.json)
"""
import json, sys
sys.path.insert(0, "."); sys.path.insert(0, "mcp")
import server
from rag import embed, store
c = store.connect()
qs = [json.loads(l) for l in open("eval/questions.jsonl", encoding="utf-8") if l.strip()]
vecs = [embed.embed_query(q["question"]) for q in qs]
exact = [[pid for _, pid in store.search(c, v, 10, kind="letter", exact=True)] for v in vecs]
out = {}
for ef in (40, 100, 200, 400):
    tot = 0.0
    for v, ex in zip(vecs, exact):
        c.run("SET enable_indexscan = on"); c.run("SET enable_seqscan = off")
        c.run("SET hnsw.ef_search = %d" % ef); c.run("SET hnsw.iterative_scan = strict_order")
        w, p = store.where(kind="letter"); p["q"] = store.vec(v)
        got = [r[0] for r in c.run("SELECT id FROM %s%s ORDER BY embedding <=> CAST(:q AS vector) LIMIT 10" % (store.TABLE, w), **p)]
        tot += len(set(got) & set(ex)) / 10.0
    out[ef] = round(tot / len(qs), 3)
    print("ef_search %3d: mean overlap with the exact top 10 = %.3f" % (ef, out[ef]))
json.dump(out, open("eval/hnsw-ef-sweep.json", "w"), indent=1)

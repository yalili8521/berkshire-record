"""Score BM25, dense and hybrid retrieval on the labeled questions. Read eval/README.md first: the metrics and
pass bars there were committed before this script was first run with the questions.

    python eval/run_eval.py            (the vector store must be up and built from this copy's corpus)

Writes eval/results-<corpus state>.json and prints the tables. The corpus state is "filled" when the letters from
berkshirehathaway.com are held in full (after fetch_letters.py) and "as-cloned" when they are openings only.
"""
import json, pathlib, random, statistics, sys, time

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "mcp"))
import server                                       # noqa: E402
from rag import embed, retrieve, store              # noqa: E402

DEPTH, KS, BOOT, SEED = 100, (1, 5, 10), 10000, 7


def first_hit(ids, gold, k):
    for r, pid in enumerate(ids[:k], 1):
        if pid in gold:
            return r
    return None


def bootstrap(a, b, seed=SEED, n=BOOT):
    """95% interval of mean(b) - mean(a) over questions resampled with replacement (paired)."""
    rnd, m, diffs = random.Random(seed), len(a), []
    for _ in range(n):
        s = [rnd.randrange(m) for _ in range(m)]
        diffs.append(sum(b[i] - a[i] for i in s) / m)
    diffs.sort()
    return round(diffs[int(0.025 * n)], 4), round(diffs[int(0.975 * n) - 1], 4)


def main():
    questions = [json.loads(l) for l in open(ROOT / "eval" / "questions.jsonl", encoding="utf-8") if l.strip()]
    idx = server.index()
    path = server.corpus_file()
    c = store.connect()
    retrieve.check_fresh(c, path)
    info = store.info(c)
    bh = [x for x in idx.chunks if x["kind"] == "letter" and str(x.get("url", "")).startswith("https://www.berkshirehathaway.com")]
    state = "as-cloned" if any(x.get("excerpt") for x in bh) else "filled"
    doc_of = {x["id"]: x["doc"] for x in idx.chunks}
    rows, times = [], {"bm25": [], "dense": [], "hybrid": []}
    embed.embed_query("warm up")                    # load the model before timing
    for q in questions:
        text, gold = q["question"], {q["gold"]}
        t = time.perf_counter(); b = [idx.chunks[i]["id"] for _, i in retrieve.bm25(idx, text, DEPTH, kind="letter")]; times["bm25"].append(time.perf_counter() - t)
        t = time.perf_counter(); d = [idx.chunks[i]["id"] for _, i in retrieve.dense(idx, text, DEPTH, c=c, kind="letter")]; times["dense"].append(time.perf_counter() - t)
        t = time.perf_counter(); h = [idx.chunks[i]["id"] for _, i in retrieve.rrf([[idx.pos[x] for x in b], [idx.pos[x] for x in d]])][:DEPTH]; times["hybrid"].append(time.perf_counter() - t + times["bm25"][-1] + times["dense"][-1])
        exact = [idx.chunks[i]["id"] for _, i in retrieve.dense(idx, text, 10, c=c, exact=True, kind="letter")]
        hnsw10 = [idx.chunks[i]["id"] for _, i in retrieve.dense(idx, text, 10, c=c, kind="letter")]
        # all kinds: the cited letter passage or the wiki passage that quotes it both count
        both = {q["gold"], q["wiki_passage"]}
        ab = [idx.chunks[i]["id"] for _, i in retrieve.bm25(idx, text, DEPTH)]
        ad = [idx.chunks[i]["id"] for _, i in retrieve.dense(idx, text, DEPTH, c=c)]
        ah = [idx.chunks[i]["id"] for _, i in retrieve.rrf([[idx.pos[x] for x in ab], [idx.pos[x] for x in ad]])][:DEPTH]
        gold_doc = doc_of[q["gold"]]
        row = {"qid": q["qid"], "gold": q["gold"], "returned": {"bm25": len(b), "dense": len(d), "hybrid": len(h)},
               "hnsw_exact_overlap10": len(set(exact) & set(hnsw10)) / 10.0}
        for name, ids, aids in (("bm25", b, ab), ("dense", d, ad), ("hybrid", h, ah)):
            r = first_hit(ids, gold, 10)
            row[name] = {"rank": first_hit(ids, gold, DEPTH), "rr10": 1.0 / r if r else 0.0,
                         "doc_hit5": any(doc_of[x] == gold_doc for x in ids[:5]),
                         "all_kinds_hit5": first_hit(aids, both, 5) is not None, "top5": ids[:5]}
        rows.append(row)
    n = len(rows)
    summary = {}
    for name in ("bm25", "dense", "hybrid"):
        ranks = [r[name]["rank"] for r in rows]
        summary[name] = {**{"recall@%d" % k: round(sum(1 for x in ranks if x and x <= k) / n, 3) for k in KS},
                         "recall@100": round(sum(1 for x in ranks if x) / n, 3),
                         "mrr@10": round(sum(r[name]["rr10"] for r in rows) / n, 3),
                         "letter_hit@5": round(sum(r[name]["doc_hit5"] for r in rows) / n, 3),
                         "all_kinds_hit@5": round(sum(r[name]["all_kinds_hit5"] for r in rows) / n, 3),
                         "median_ms": round(1000 * statistics.median(times[name]), 1)}
    rr = {name: [r[name]["rr10"] for r in rows] for name in ("bm25", "dense", "hybrid")}
    hit10 = {name: [1.0 if r[name]["rank"] and r[name]["rank"] <= 10 else 0.0 for r in rows] for name in ("bm25", "dense", "hybrid")}
    tests = {}
    for name in ("dense", "hybrid"):
        tests[name + " - bm25"] = {"mrr@10 diff": round(summary[name]["mrr@10"] - summary["bm25"]["mrr@10"], 3), "mrr@10 95% interval": bootstrap(rr["bm25"], rr[name]),
                                   "recall@10 diff": round(summary[name]["recall@10"] - summary["bm25"]["recall@10"], 3), "recall@10 95% interval": bootstrap(hit10["bm25"], hit10[name])}
    overlap = round(sum(r["hnsw_exact_overlap10"] for r in rows) / n, 3)
    min_returned = min(min(r["returned"].values()) for r in rows)
    bars = {"P1 every question gets 10 or more letter passages from every system": min_returned >= 10,
            "P2 hybrid beats BM25 on MRR@10 (interval above zero)": tests["hybrid - bm25"]["mrr@10 95% interval"][0] > 0,
            "P3 dense beats BM25 on MRR@10 (interval above zero)": tests["dense - bm25"]["mrr@10 95% interval"][0] > 0,
            "P4 HNSW top 10 matches an exact scan, mean overlap 0.95 or more": overlap >= 0.95}
    out = {"corpus_state": state, "corpus_file": path.name, "corpus_sha256": info.get("corpus_sha256"), "model": info.get("model"),
           "questions": n, "depth": DEPTH, "rrf_k": retrieve.K, "summary": summary, "paired_bootstrap": tests,
           "hnsw_exact_overlap@10": overlap, "min_letter_passages_returned": min_returned, "pass_bars": bars,
           "run_at": time.strftime("%Y-%m-%dT%H:%M:%S"), "per_question": rows}
    (ROOT / "eval" / ("results-%s.json" % state)).write_text(json.dumps(out, indent=1), encoding="utf-8", newline="\n")
    print("corpus: %s (%s), %d questions, model %s" % (state, path.name, n, info.get("model")))
    print("%-7s %9s %9s %10s %10s %7s %13s %16s %10s" % ("", "recall@1", "recall@5", "recall@10", "recall@100", "MRR@10", "letter hit@5", "all kinds hit@5", "median ms"))
    for name, s in summary.items():
        print("%-7s %9.3f %9.3f %10.3f %10.3f %7.3f %13.3f %16.3f %10.1f" % (name, s["recall@1"], s["recall@5"], s["recall@10"], s["recall@100"], s["mrr@10"], s["letter_hit@5"], s["all_kinds_hit@5"], s["median_ms"]))
    for k, v in tests.items():
        print("%-14s MRR@10 %+.3f %s   recall@10 %+.3f %s" % (k, v["mrr@10 diff"], v["mrr@10 95% interval"], v["recall@10 diff"], v["recall@10 95% interval"]))
    print("HNSW vs exact scan, mean overlap of the top 10: %.3f" % overlap)
    for k, v in bars.items():
        print(("PASS " if v else "MISS ") + k)


if __name__ == "__main__":
    main()

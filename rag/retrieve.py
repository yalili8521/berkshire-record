"""Three rankings over the same passages, all as (score, position in the BM25 index) best first:

bm25    the keyword index in mcp/server.py, unchanged
dense   nearest neighbours of the question's embedding in the pgvector store
hybrid  reciprocal rank fusion of the two: each passage scores the sum of 1 / (K + rank) over the lists it is in

Filters (year_from, year_to, kind) apply inside each ranking, before fusion.
"""
import hashlib

from . import embed, store

K = 60          # the usual constant for reciprocal rank fusion (Cormack, Clarke and Buettcher, 2009)
DEPTH = 100     # how far down each list fusion reads

_conn = None
_checked = {}


def file_hash(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def conn():
    global _conn
    if _conn is None:
        _conn = store.connect()
    return _conn


def check_fresh(c, corpus_path):
    """Refuse to answer from vectors built over a different corpus file (for example before fetch_letters.py)."""
    key = str(corpus_path)
    if key not in _checked:
        built = store.info(c).get("corpus_sha256")
        _checked[key] = file_hash(corpus_path)
        if built != _checked[key]:
            _checked.pop(key)
            raise RuntimeError("the vector store was built from a different corpus file: run python -m rag.build_vectors again")


def rrf(rankings, k=K):
    """rankings: lists of positions, best first. Returns (score, position) best first; ties keep first-seen order."""
    score, order = {}, []
    for ranking in rankings:
        for r, i in enumerate(ranking, 1):
            if i not in score:
                score[i] = 0.0
                order.append(i)
            score[i] += 1.0 / (k + r)
    first = {i: n for n, i in enumerate(order)}
    return sorted(((s, i) for i, s in score.items()), key=lambda x: (-x[0], first[x[1]]))


def bm25(idx, query, depth=DEPTH, **filters):
    return idx.rank(query, **filters)[:depth]


def dense(idx, query, depth=DEPTH, c=None, exact=False, **filters):
    c = c or conn()
    out = []
    for sim, pid in store.search(c, embed.embed_query(query), depth, exact=exact, **filters):
        if pid not in idx.pos:
            raise RuntimeError("the vector store holds passage %s, which this corpus does not: rebuild it" % pid)
        out.append((sim, idx.pos[pid]))
    return out


def hybrid(idx, query, depth=DEPTH, c=None, **filters):
    a = [i for _, i in bm25(idx, query, depth, **filters)]
    b = [i for _, i in dense(idx, query, depth, c=c, **filters)]
    return rrf([a, b])[:depth]


def ranked(idx, corpus_path, query, mode, depth=DEPTH, **filters):
    """The entry point for mcp/server.py."""
    if mode == "bm25":
        return bm25(idx, query, depth, **filters)
    c = conn()
    check_fresh(c, corpus_path)
    if mode == "dense":
        return dense(idx, query, depth, c=c, **filters)
    if mode == "hybrid":
        return hybrid(idx, query, depth, c=c, **filters)
    raise ValueError("mode must be bm25, dense or hybrid")

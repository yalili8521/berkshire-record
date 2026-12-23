"""Embed every passage of this copy's corpus and load the pgvector store.

    npm start --prefix pg          (in another terminal: the local PostgreSQL with pgvector; skip with your own)
    python -m rag.build_vectors

It reads the same corpus file as mcp/server.py, so after fetch_letters.py the letters are embedded in full; in a
copy as cloned only the opening of each letter passage exists to embed. It records which file it read, so a search
refuses to run against vectors built from another state of the corpus. Rebuilding replaces the table.
"""
import argparse, pathlib, sys, time

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "mcp"))

import server                                          # noqa: E402  the BM25 index and its corpus loader
from rag import embed, retrieve, store                 # noqa: E402


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--batch", type=int, default=32)
    a = ap.parse_args(argv)
    path = server.corpus_file()
    chunks = server.index().chunks
    t0 = time.time()
    vectors = embed.embed_passages([embed.passage_text(c) for c in chunks], batch_size=a.batch)
    t1 = time.time()
    c = store.connect()
    store.create(c)
    store.insert(c, [(ch["id"], ch["doc"], ch["kind"], ch.get("year") if isinstance(ch.get("year"), int) else None, v)
                     for ch, v in zip(chunks, vectors)])
    store.index(c)
    store.set_info(c, {"model": embed.MODEL, "dim": embed.DIM, "passages": len(chunks),
                       "excerpt_passages": sum(1 for ch in chunks if ch.get("excerpt")),
                       "corpus_file": path.name, "corpus_sha256": retrieve.file_hash(path),
                       "built_at": time.strftime("%Y-%m-%dT%H:%M:%S")})
    n = c.run("SELECT count(*) FROM %s" % store.TABLE)[0][0]
    print("embedded %d passages (%d excerpt only) with %s in %.0f s; %d rows in %s, HNSW index built, %.0f s in all"
          % (len(chunks), sum(1 for ch in chunks if ch.get("excerpt")), embed.MODEL, t1 - t0, n, store.TABLE, time.time() - t0))


if __name__ == "__main__":
    main()

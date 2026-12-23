"""The vector store: one PostgreSQL table with a pgvector column and an HNSW index on cosine distance.

Any PostgreSQL with the pgvector extension works. Point BERKSHIRE_RECORD_DB at it, for example
    postgresql://user:password@host:5432/dbname
Without it the store expects the local server in pg/ (PGlite, PostgreSQL compiled to WebAssembly, with pgvector),
started by `npm start --prefix pg`, at postgresql://postgres@127.0.0.1:55432/postgres.
A dedicated variable, not DATABASE_URL, so the store never lands in some other project's database by accident.
"""
import os
from urllib.parse import unquote, urlparse

from .embed import DIM

LOCAL = "postgresql://postgres@127.0.0.1:55432/postgres"
TABLE = "passage_vectors"


def dsn():
    return os.environ.get("BERKSHIRE_RECORD_DB") or LOCAL


def connect(url=None):
    import pg8000.native
    u = urlparse(url or dsn())
    if u.scheme not in ("postgres", "postgresql"):
        raise ValueError("BERKSHIRE_RECORD_DB must be a postgresql:// address")
    kw = {"user": unquote(u.username or "postgres"), "host": u.hostname or "127.0.0.1", "port": u.port or 5432,
          "database": (u.path or "/postgres").lstrip("/") or "postgres"}
    if u.password:
        kw["password"] = unquote(u.password)
    if "sslmode=require" in (u.query or ""):
        import ssl
        kw["ssl_context"] = ssl.create_default_context()
    return pg8000.native.Connection(**kw)


def vec(v):
    return "[" + ",".join("%.7f" % x for x in v) + "]"


def create(conn):
    """Drop and recreate the table: a rebuild always starts empty, so a store never mixes two corpora."""
    conn.run("CREATE EXTENSION IF NOT EXISTS vector")
    conn.run("DROP TABLE IF EXISTS %s" % TABLE)
    conn.run("DROP TABLE IF EXISTS build_info")
    conn.run("CREATE TABLE %s (id text PRIMARY KEY, doc text NOT NULL, kind text NOT NULL, year int, "
             "embedding vector(%d) NOT NULL)" % (TABLE, DIM))
    conn.run("CREATE TABLE build_info (key text PRIMARY KEY, value text NOT NULL)")


def insert(conn, rows, batch=100):
    """rows: (id, doc, kind, year, vector)."""
    for i in range(0, len(rows), batch):
        part = rows[i:i + batch]
        params, values = {}, []
        for j, (pid, doc, kind, year, v) in enumerate(part):
            values.append("(:i%d, :d%d, :k%d, :y%d, CAST(:v%d AS vector))" % (j, j, j, j, j))
            params.update({"i%d" % j: pid, "d%d" % j: doc, "k%d" % j: kind, "y%d" % j: year, "v%d" % j: vec(v)})
        conn.run("INSERT INTO %s (id, doc, kind, year, embedding) VALUES %s" % (TABLE, ", ".join(values)), **params)


def index(conn):
    conn.run("CREATE INDEX %s_hnsw ON %s USING hnsw (embedding vector_cosine_ops)" % (TABLE, TABLE))
    # Without statistics the planner guesses a filtered query matches a handful of rows and scans the table instead
    # of using the index (found in the first evaluation run, see eval/README.md).
    conn.run("ANALYZE %s" % TABLE)


def set_info(conn, info):
    for k, v in info.items():
        conn.run("INSERT INTO build_info (key, value) VALUES (:k, :v) ON CONFLICT (key) DO UPDATE SET value = :v", k=k, v=str(v))


def info(conn):
    return dict(conn.run("SELECT key, value FROM build_info"))


def where(year_from=None, year_to=None, kind=None):
    parts, params = [], {}
    if kind:
        parts.append("kind = :kind"); params["kind"] = kind
    if year_from is not None:
        parts.append("year >= :yf"); params["yf"] = int(year_from)
    if year_to is not None:
        parts.append("year <= :yt"); params["yt"] = int(year_to)
    return (" WHERE " + " AND ".join(parts)) if parts else "", params


def search(conn, query_vec, k=100, year_from=None, year_to=None, kind=None, exact=False):
    """Nearest passages by cosine distance, as (similarity, id).

    Default: through the HNSW index. The table scan is switched off for the query, so the planner cannot quietly
    fall back to an exact scan, and pgvector's iterative scan keeps reading the index until a filtered query has
    its k rows (plain HNSW filters after the search and can come back short). exact=True scans every row instead;
    the evaluation uses it to measure what the approximate index loses."""
    w, params = where(year_from, year_to, kind)
    if exact:
        conn.run("SET enable_indexscan = off")
        conn.run("SET enable_seqscan = on")
    else:
        conn.run("SET enable_indexscan = on")
        conn.run("SET enable_seqscan = off")
        conn.run("SET hnsw.ef_search = %d" % max(40, min(1000, 2 * k)))
        conn.run("SET hnsw.iterative_scan = strict_order")
    params["q"] = vec(query_vec)
    rows = conn.run("SELECT id, 1 - (embedding <=> CAST(:q AS vector)) FROM %s%s ORDER BY embedding <=> CAST(:q AS vector) LIMIT %d"
                    % (TABLE, w, int(k)), **params)
    return [(float(sim), pid) for pid, sim in rows]

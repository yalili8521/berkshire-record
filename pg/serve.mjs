// A local PostgreSQL with pgvector for the vector store, with nothing to install system-wide: PGlite is
// PostgreSQL compiled to WebAssembly, and its pgvector package is the pgvector extension built for it.
// It speaks the ordinary PostgreSQL protocol, so the Python side uses a plain PostgreSQL client and would
// work unchanged against any other PostgreSQL with pgvector (set BERKSHIRE_RECORD_DB).
//
//   npm install --prefix pg      (once)
//   npm start --prefix pg        (keep it running; Ctrl+C to stop)
//
// Data lives in ../.pgdata (git-ignored). Port 55432 on 127.0.0.1 only. One client at a time.
import { fileURLToPath } from "node:url";
import { dirname, join } from "node:path";
import { PGlite } from "@electric-sql/pglite";
import { vector } from "@electric-sql/pglite-pgvector";
import { PGLiteSocketServer } from "@electric-sql/pglite-socket";

const here = dirname(fileURLToPath(import.meta.url));
const dataDir = process.env.PGDATA_DIR || join(here, "..", ".pgdata");
const port = Number(process.env.PG_PORT || 55432);

const db = await PGlite.create({ dataDir, extensions: { vector } });
await db.exec("CREATE EXTENSION IF NOT EXISTS vector;");
const v = await db.query("SELECT version() AS pg, (SELECT extversion FROM pg_extension WHERE extname = 'vector') AS vector");
const server = new PGLiteSocketServer({ db, port, host: "127.0.0.1" });
await server.start();
console.log(`${v.rows[0].pg.split(" on ")[0]}, pgvector ${v.rows[0].vector}, listening on 127.0.0.1:${port}`);
const stop = async () => { await server.stop(); await db.close(); process.exit(0); };
process.on("SIGINT", stop);
process.on("SIGTERM", stop);

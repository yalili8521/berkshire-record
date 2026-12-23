"""Dense and hybrid retrieval for The Berkshire Record.

embed.py          a local open embedding model (BAAI/bge-small-en-v1.5 through fastembed, ONNX; no API key)
store.py          the vector store: PostgreSQL with pgvector, an HNSW index on cosine distance
retrieve.py       BM25 (the existing index in mcp/server.py), dense, and hybrid by reciprocal rank fusion
build_vectors.py  embeds every passage of the local corpus and loads the store

The keyword search in mcp/server.py needs none of this; only modes "dense" and "hybrid" do.
"""

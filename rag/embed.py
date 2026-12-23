"""Text to vectors with a small open model that runs on the CPU. The weights download once (about 67 MB) from
Hugging Face into the fastembed cache; after that nothing leaves the machine."""
import math

MODEL = "BAAI/bge-small-en-v1.5"
DIM = 384
MAX_TOKENS = 512                     # the model reads at most this many tokens; longer passages are cut, see README
# The model card's instruction for short queries against passages. Passages are embedded without it.
QUERY_PREFIX = "Represent this sentence for searching relevant passages: "

_model = None


def model():
    global _model
    if _model is None:
        from fastembed import TextEmbedding
        _model = TextEmbedding(MODEL)
    return _model


def passage_text(chunk):
    """What is embedded for a passage: its document title, then its text (the opening only, in an excerpt copy)."""
    return (chunk.get("title", "") + "\n" + chunk.get("text", "")).strip()


def unit(v):
    v = [float(x) for x in v]
    n = math.sqrt(sum(x * x for x in v)) or 1.0
    return [x / n for x in v]


def embed_passages(texts, batch_size=32):
    return [unit(v) for v in model().embed(list(texts), batch_size=batch_size)]


def embed_query(text):
    return unit(next(iter(model().embed([QUERY_PREFIX + text]))))

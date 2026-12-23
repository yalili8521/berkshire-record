"""Draw the evaluation's answer passages from the record itself, before any question is written or any search run.

    python eval/make_pool.py           (in a copy filled by fetch_letters.py; writes eval/candidates.jsonl)

The compiled wiki pages quote the letters and say where each quotation comes from, e.g.
    "We never want to count on the kindness of strangers" (letter-2008 §24)
§24 is passage letter-2008#24. A candidate is such a quotation that is found word for word (quote marks, dashes,
spaces and case aside) in the passage it cites. The cited passage is then the labeled answer: it is known to say
what the question will ask about, and the label never depended on what any retriever returns.

Kept: letters of 1977 to 2024 and the 2025 Thanksgiving letter (the ones fetch_letters.py fills from
berkshirehathaway.com), quotations of 10 words or more, one quotation per passage. 100 are drawn with a fixed seed.
"""
import json, pathlib, random, re, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "mcp"))
import server  # noqa: E402

SEED, N, MIN_WORDS = 20261223, 100, 10
MARKS = {"\u2018": "'", "\u2019": "'", "\u201c": '"', "\u201d": '"', "\x91": "'", "\x92": "'", "\x93": '"', "\x94": '"',
         "\u2013": "-", "\u2014": "-", "\x96": "-", "\x97": "-", "\u00a0": " "}
CITE = re.compile(r'"([^"]{40,700})"\s*\(\s*\[*\s*(letter-\d{4}|thanksgiving-2025)\s*\]*\s*§\s*(\d+)\s*\)')


def norm(text):
    for a, b in MARKS.items():
        text = text.replace(a, b)
    text = re.sub(r"\s*-+\s*", "-", text.lower())
    return " ".join(text.split())


def main():
    chunks = server.index().chunks
    by_id = {c["id"]: c for c in chunks}
    if any(c.get("excerpt") for c in chunks if c["kind"] == "letter" and str(c.get("url", "")).startswith("https://www.berkshirehathaway.com")):
        sys.exit("Run fetch_letters.py first: the candidates are checked against the full text of the letters.")
    seen, pool = set(), []
    for w in chunks:
        if w["kind"] != "wiki":
            continue
        text = " ".join(w["text"].split())
        for m in CITE.finditer(text):
            quote, doc, n = m.group(1).strip(), m.group(2), m.group(3)
            pid = "%s#%s" % (doc, n)
            gold = by_id.get(pid)
            if not gold or gold["kind"] != "letter" or gold.get("excerpt") or pid in seen:
                continue
            if not (1977 <= int(gold.get("year") or 0) <= 2025) or len(quote.split()) < MIN_WORDS:
                continue
            frags = [f.strip(" .,;:") for f in re.split(r"\.{3,}|\u2026|\[[^\]]*\]", norm(quote))]
            if not all(f in norm(gold["text"]) for f in frags if len(f.split()) >= 3):
                continue
            start = max(0, text.rfind(". ", 0, m.start()) + 2)
            end = text.find(". ", m.end())
            context = text[start:(end + 1 if end != -1 else len(text))]
            seen.add(pid)
            pool.append({"gold": pid, "gold_year": gold["year"], "wiki_passage": w["id"], "wiki_page": w["title"],
                         "quote": quote, "wiki_sentence": context[:700]})
    pool.sort(key=lambda x: x["gold"])
    picked = sorted(random.Random(SEED).sample(pool, min(N, len(pool))), key=lambda x: (x["gold_year"], x["gold"]))
    with open(ROOT / "eval" / "candidates.jsonl", "w", encoding="utf-8", newline="\n") as f:
        for i, c in enumerate(picked, 1):
            f.write(json.dumps({"qid": "q%03d" % i, **c}, ensure_ascii=False) + "\n")
    years = sorted({c["gold_year"] for c in picked})
    print("eligible quotations: %d passages; drew %d, letters of %d different years (%d to %d)"
          % (len(pool), len(picked), len(years), years[0], years[-1]))


if __name__ == "__main__":
    main()

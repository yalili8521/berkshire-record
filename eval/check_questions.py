"""Check the written questions against the rules they were written under, before any scoring.

    python eval/check_questions.py

Flags any question that repeats three or more consecutive words of its quotation (proper names and the listed
terms of art aside), mentions a passage id or section mark, or does not line up with eval/candidates.jsonl.
"""
import json, pathlib, re, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
TERMS = {"float", "mr. market", "book value", "intrinsic value", "look-through earnings", "berkshire hathaway", "warren buffett"}


def words(text):
    return re.findall(r"[a-z0-9']+", text.lower().replace("\u2019", "'"))


def main():
    cands = [json.loads(l) for l in open(ROOT / "eval" / "candidates.jsonl", encoding="utf-8") if l.strip()]
    qs = [json.loads(l) for l in open(ROOT / "eval" / "questions.jsonl", encoding="utf-8") if l.strip()]
    problems = []
    if [c["qid"] for c in cands] != [q["qid"] for q in qs]:
        problems.append("qids differ from candidates.jsonl")
    for c, q in zip(cands, qs):
        if (q["gold"], q["wiki_passage"]) != (c["gold"], c["wiki_passage"]):
            problems.append("%s: gold or wiki_passage changed" % q["qid"])
        if re.search(r"#\d|§|letter-\d{4}", q["question"]):
            problems.append("%s: mentions an id" % q["qid"])
        caps = {w.lower() for w in re.findall(r"\b[A-Z][a-zA-Z'.-]+", c["quote"]) if not c["quote"].startswith(w)}
        qw, cw = words(q["question"]), words(c["quote"])
        grams = {tuple(cw[i:i + 3]) for i in range(len(cw) - 2)}
        for i in range(len(qw) - 2):
            g = tuple(qw[i:i + 3])
            if g in grams and not any(w in caps for w in g) and " ".join(g) not in " ".join(TERMS):
                problems.append("%s: repeats '%s' from the quotation" % (q["qid"], " ".join(g)))
                break
        n = len(q["question"].split())
        if not 6 <= n <= 30:
            problems.append("%s: %d words" % (q["qid"], n))
    print("%d questions checked, %d problems" % (len(qs), len(problems)))
    for p in problems:
        print("  " + p)
    sys.exit(1 if problems else 0)


if __name__ == "__main__":
    main()

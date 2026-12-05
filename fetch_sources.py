"""Build the full corpus on your own machine: every source that is not on Berkshire's own site.

Run fetch_letters.py first (the shareholder letters, from berkshirehathaway.com). This script then goes to the
third-party copies listed in corpus/sources.json and SOURCES.md for the rest: the 1971 to 1976 letters, Charlie
Munger's Wesco letters, the Owner's Manual, the Fortune essays, the university talks, the interviews and the
meeting notes. It downloads each one to your computer, cuts it into the same passages the wiki pages cite, and
adds them to your local copy. Nothing is uploaded. None of these texts is in this repository, and they are other
people's work: keep what you build for your own reading and do not republish it.

    python fetch_sources.py              download (about 60 files, one a second), fill, report
    python fetch_sources.py --dry-run    report what would be filled, change nothing
    python fetch_sources.py --kind talk  only one kind: letter, munger, essay, talk, interview, notes

How it lines the text up without shipping any of it: corpus/passages.index.jsonl holds, for each passage, the
counts of its words, its length, and a fingerprint of its first forty letters. The script finds the fingerprint in
the text you downloaded, cuts the passage, and keeps it only if its words match the counts by 90% or more. A
passage that does not match is left out; it is never guessed. Hosts change and some refuse scripts, so expect
some documents to fail: the report says which.

Not fetched, on purpose: the Buffett Partnership letters of 1957 to 1970. The copies in circulation carry a
request not to post them, so this project neither ships nor downloads them.
"""
import hashlib, json, sys

import fetch_letters as fl

INDEX = fl.HERE / "corpus" / "passages.index.jsonl"
YEARS = fl.HERE / "corpus" / "years.json"
K = 40                                    # the fingerprint covers this many letters and digits


def fingerprint(s):
    return hashlib.blake2b(s.encode("ascii", "ignore"), digest_size=6).hexdigest()


def match_index(text, ps):
    """Cut one reading into the passages the index describes, by fingerprint. Returns {position in ps: full text}."""
    flat, pos = fl.squash(text)
    where = {}
    for k in {r["k"] for r in ps}:        # nearly always one value, forty
        want = {r["a"] for r in ps if r["k"] == k}
        for i in range(len(flat) - k + 1):
            h = fingerprint(flat[i:i + k])
            if h in want:
                where.setdefault((k, h), []).append(i)
    starts, at = [], 0
    for r in ps:
        hit = next((i for i in where.get((r["k"], r["a"]), []) if i >= at), -1)
        starts.append(hit)
        if hit >= 0:
            at = hit + 1
    got = {}
    for i, r in enumerate(ps):
        if starts[i] < 0:
            continue
        end = starts[i] + r["n"]          # the passage's own length; the next start is used when it agrees
        nxt = starts[i + 1] if i + 1 < len(ps) else -1
        if nxt > starts[i] and abs((nxt - starts[i]) - r["n"]) <= 0.05 * r["n"]:
            end = nxt
        body = fl.tidy(text[pos[starts[i]]:(pos[end] if end < len(pos) else len(text))])
        if fl.same_words(fl.bag(r.get("title", ""), body), r["tf"]) >= 0.9:
            got[i] = body
    return got


def main():
    dry = "--dry-run" in sys.argv
    only = sys.argv[sys.argv.index("--kind") + 1] if "--kind" in sys.argv else None
    rows = fl.load_rows()
    have = {r["id"] for r in rows}
    jobs = {}                             # doc -> (url, passages, matcher, kind)
    for r in rows:                        # excerpts that Berkshire does not host, and any letter still unfilled
        if r.get("excerpt"):
            jobs.setdefault(r["doc"], (r["url"], [], fl.match, r["kind"]))[1].append(r)
    if INDEX.exists():
        with open(INDEX, encoding="utf-8", newline="\n") as f:
            for line in f:
                if line.strip():
                    r = json.loads(line)
                    if r["id"] not in have:
                        jobs.setdefault(r["doc"], (r["url"], [], match_index, r["kind"]))[1].append(r)
    if only:
        jobs = {d: j for d, j in jobs.items() if j[3] == only}
    if not jobs:
        sys.exit("Nothing to fetch: every passage this copy knows about is already filled.")
    total = {}
    added, need_pdf = [], []
    for doc, (url, ps, matcher, kind) in jobs.items():
        best, problem = fl.best_reading(url, ps, matcher)
        note = ""
        if problem == "pdf":
            need_pdf.append(doc); note = "  (PDF: pip install pypdf)"
        elif problem:
            note = "  (could not read: %s)" % problem[:70]
        if not dry:
            for i, body in best.items():
                r = ps[i]
                if matcher is fl.match:   # an excerpt row already in the corpus: put the text in
                    r["text"] = body
                    for k in ("excerpt", "tf", "len"):
                        r.pop(k, None)
                else:                     # a passage this copy did not have: add it
                    added.append({"id": r["id"], "doc": r["doc"], "kind": r["kind"], "title": r["title"], "year": r.get("year"), "url": r["url"], "text": body})
        t = total.setdefault(kind, [0, 0]); t[0] += len(best); t[1] += len(ps)
        print("%-58s %3d of %3d%s" % (doc[:58], len(best), len(ps), note))
    print()
    for kind, (ok, n) in sorted(total.items()):
        print("%-10s %4d of %4d passages" % (kind, ok, n))
    if need_pdf:
        print("\n%d documents are PDF files and were skipped. Run:  pip install pypdf   then run this again." % len(need_pdf))
    if dry or not sum(t[0] for t in total.values()):
        return
    if added:                             # keep each document's passages together and in order
        num = lambda r: int(r["id"].rsplit("#", 1)[1])
        added.sort(key=lambda r: (r["doc"], num(r)))
        rows.extend(added)
        try:                              # let the year pages list the new documents
            years = json.loads(YEARS.read_text(encoding="utf-8"))
            for doc in sorted({r["doc"] for r in added}):
                ps = [r for r in added if r["doc"] == doc]
                entry = years.get(str(ps[0].get("year")))
                if entry is not None and not any(d.get("doc") == doc for d in entry.get("docs", [])):
                    entry.setdefault("docs", []).append({"doc": doc, "kind": ps[0]["kind"], "title": ps[0]["title"], "url": ps[0]["url"],
                                                         "words": sum(len(p["text"].split()) for p in ps), "excerpt": " ".join(ps[0]["text"].split()[:60])})
            YEARS.write_text(json.dumps(years, ensure_ascii=False), encoding="utf-8")
        except (OSError, ValueError):
            pass
    fl.save_rows(rows)
    fl.set_excerpt_kinds(rows)
    print("\nYour local copy now holds these texts. Serve it with:  python -m http.server 8792")
    print("They are other people's work. This copy is for your own reading: please do not publish it.")


if __name__ == "__main__":
    main()

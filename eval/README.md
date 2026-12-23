# Retrieval evaluation: BM25, dense and hybrid

Does embedding search, or embedding search fused with the keyword index, find the right letter passage more often than the keyword index alone?

Everything above "Results" was committed before any question was scored. The results section was added after the run, and nothing above it was changed.

## The question set

`questions.jsonl`: 100 questions, each labeled with the one letter passage that answers it. How it was built:

1. **Answers first, from the record.** The compiled wiki pages quote the letters and cite the passage, for example `"..." (letter-2008 §24)`, which is passage `letter-2008#24`. `make_pool.py` collects every such quotation, keeps those found word for word in the passage they cite (in a copy filled by `fetch_letters.py`), of 10 words or more, one per passage, from the letters of 1977 to 2024 and the 2025 Thanksgiving letter. That left 671 passages; 100 were drawn with a fixed seed (20261223) into `candidates.jsonl`. The label is the cited passage, so it never depended on what any retriever returns.
2. **Questions second, blind.** A separate model (Claude Sonnet 5.5, run as a subagent) wrote one question per candidate from the quotation and the wiki sentence around it, under written rules: ask the specific point the quotation makes; use the company, person and year the wiki sentence names; paraphrase, repeating no run of three words from the quotation except names and terms of art; no passage ids. It could read only `candidates.jsonl`: not the letter passages, not the corpus, and it ran no search.
3. **Checked mechanically.** `check_questions.py` rejects any question that repeats three consecutive words of its quotation, mentions an id, or changed a label. All 100 pass.

## What is measured

- **Primary: letters only.** Each system ranks the letter passages (`kind = letter`) for each question, down to 100. Measured: recall at 1, 5, 10 and 100 (the share of questions whose labeled passage is in the top k), MRR at 10 (mean of 1 / rank of the labeled passage, 0 below rank 10), and letter hit at 5 (any passage of the right letter in the top 5, which forgives a neighbouring passage of the same letter).
- **Secondary: all kinds.** The same questions over the whole corpus; a hit at 5 counts either the labeled letter passage or the wiki passage that quotes it.
- **The approximate index.** For every question, the top 10 from the HNSW index against the top 10 from an exact scan of all rows: mean overlap.
- **Speed.** Median time per question on this machine, for scale only.

Systems, fixed before the run:

| System | What it is |
|---|---|
| bm25 | The book's existing keyword index (`mcp/server.py`, k1 1.4, b 0.75), its raw ranking |
| dense | `BAAI/bge-small-en-v1.5` (384 dimensions) through fastembed; passages embedded as title plus text, cut at 512 tokens; queries with the model's retrieval instruction; PostgreSQL + pgvector, HNSW on cosine distance, `ef_search` 200 |
| hybrid | Reciprocal rank fusion of the bm25 and dense top 100, K = 60 |

Rankings are scored raw, before the server's limit of two passages per document.

Two corpus states are scored. **Filled** (primary): the letters from berkshirehathaway.com held in full, as after `fetch_letters.py`. **As cloned**: the letters as this repository ships them, an opening and the word counts of each passage. BM25 reads the full word counts in both states; dense can read only the opening in the second, so it is expected to lose there.

Differences between systems are tested with a paired bootstrap over the 100 questions (10,000 resamples, seed 7): a 95% interval for the difference in MRR at 10 and in recall at 10.

## Pass bars, fixed before the run

Each bar decides one sentence that may be said about the system. All numbers are reported whether a bar passes or not.

| Bar | Passes when | Allows saying |
|---|---|---|
| P1 | Every system returns at least 10 letter passages for every question | Dense and hybrid retrieval over a pgvector store run end to end, measured on 100 labeled questions |
| P2 | Filled corpus: the 95% interval of hybrid minus bm25 in MRR at 10 lies above zero | Hybrid retrieval improved MRR at 10 over BM25, from x to y |
| P3 | Filled corpus: the 95% interval of dense minus bm25 in MRR at 10 lies above zero | Dense retrieval alone improved MRR at 10 over BM25, from x to y |
| P4 | Mean overlap of HNSW and exact top 10 is 0.95 or more | The approximate index matched an exact scan on at least 95% of the top 10 |

No setting (model, prefix, K, depth, `ef_search`) is changed after seeing a score. If a bug is found after a run, it is fixed and the run repeated, and both runs are reported.

## What this does not show

- Only retrieval. Nothing here measures whether an answer written from the passages is right.
- One label per question. Buffett often made the same point in several letters; a system that finds another passage saying the same thing scores a miss. Letter hit at 5 forgives only a neighbour in the same letter.
- The questions were written by a language model from the wiki's paraphrase of each passage, not by readers; real questions may be vaguer.
- 100 questions, one run, one machine.

## Reproduce

In a copy filled by `fetch_letters.py`, with the vector store up and built (main README, Vector search):

```
python eval/check_questions.py
python eval/run_eval.py
```

`make_pool.py` rebuilds `candidates.jsonl` from scratch (same seed, same 100) in a filled copy.

## Results

Added after the runs, on 2026-12-23. Two runs were scored; the second is the one that counts.

**Run 1 had a bug.** After loading, PostgreSQL had no column statistics, estimated that 17 letter rows matched `kind = letter`, and answered every letters-only dense query with an exact scan instead of the HNSW index. So run 1's dense ranking was an exact nearest-neighbour search, and bar P4 compared an exact scan with an exact scan (overlap 1.000), which tested nothing. The fix (commit e61981d): the build runs `ANALYZE` after creating the index, and an index search switches the table scan off and uses pgvector's iterative scan so a filtered query still returns all its rows. A test now checks that a filtered top-100 query's plan uses the index. Nothing else changed between the runs: same questions, model, embeddings, K, depth and `ef_search`. Run 1 is kept in `results-*-run1.json`.

### Run 2, filled corpus (primary)

Letters only, 100 questions, `results-filled.json`:

| System | recall@1 | recall@5 | recall@10 | recall@100 | MRR@10 | letter hit@5 | all kinds hit@5 | median ms |
|---|---|---|---|---|---|---|---|---|
| bm25 | 0.33 | 0.54 | 0.64 | 0.86 | 0.416 | 0.67 | 0.60 | 7.5 |
| dense | 0.23 | 0.47 | 0.56 | 0.84 | 0.325 | 0.56 | 0.55 | 28.8 |
| hybrid | 0.30 | 0.58 | 0.69 | 0.93 | 0.417 | 0.68 | 0.69 | 36.9 |

Paired bootstrap, 95% intervals:

| Difference | MRR@10 | recall@10 |
|---|---|---|
| hybrid minus bm25 | +0.001 (−0.064 to +0.064) | +0.05 (−0.03 to +0.14) |
| dense minus bm25 | −0.091 (−0.186 to +0.002) | −0.08 (−0.19 to +0.04) |

| Bar | Result |
|---|---|
| P1 every system returns 10 or more letter passages for every question | **Pass** |
| P2 hybrid beats bm25 on MRR@10 | **Miss**: the two are level (0.417 and 0.416) |
| P3 dense beats bm25 on MRR@10 | **Miss**: dense is lower (0.325) |
| P4 HNSW top 10 overlaps an exact scan by 0.95 or more | **Miss**: 0.921 |

### Run 2, as cloned

Letters only, `results-as-cloned.json`. As expected, dense search over the openings alone is far behind: MRR@10 bm25 0.415, dense 0.201, hybrid 0.301; recall@10 0.64, 0.32, 0.52. Hybrid is worse than bm25 here (MRR@10 −0.114, interval −0.206 to −0.022). HNSW against exact top 10: 0.723. Without the letters' text, use bm25.

### What the numbers say

- On these questions the keyword index is hard to beat. The questions name companies, people and years, and in both corpus states BM25 counts every word of every letter passage. A small general-purpose embedding model (33 million parameters) does not find the exact passage as often.
- Hybrid does not change the top of the list, but it reaches further down: the labeled passage is in its top 100 for 93 questions against 86 for bm25, and in its top 10 for 12 questions where bm25 missed it, against 7 the other way. These counts are descriptive; no bar was set on them, so they are not tested claims.
- Over all kinds, where the wiki passage that quotes the letter also counts, hybrid finds a correct passage in the top 5 for 69 questions, bm25 for 60. Also descriptive.
- The HNSW index at the setting P4 used (`ef_search` 40, the setting a 10-result query got) found 92.1% of an exact scan's top 10. Not pre-registered, measured after the miss (`hnsw_ef_sweep.py`, `hnsw-ef-sweep.json`): 96.5% at `ef_search` 100, 99.1% at 200 (the setting of the depth-100 rankings scored above), 99.9% at 400.
- Every query is fast at this size: median 7.5 ms bm25, 28.8 ms dense (most of it embedding the question on the CPU), 36.9 ms hybrid.

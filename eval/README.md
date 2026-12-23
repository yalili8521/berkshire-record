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

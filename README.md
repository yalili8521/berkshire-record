# The Berkshire Record

A Buffett encyclopedia you can question, in the form of a book. Ask about a company, a decision or an idea, and an AI composes the answer from about 300 compiled pages and an index of Warren Buffett's shareholder letters, with a numbered note on every claim that points to its source.

**Read it here: https://yalili8521.github.io/berkshire-record/**

Warren Buffett died on December 1, 2026. This is an AI reading aid built on the record he left. It is not him, it does not speak for him, his family or Berkshire Hathaway, and nothing in it is personal investment advice.

## What this copy holds, and what it does not

- **About 300 wiki pages** on companies, people, ideas and decisions, compiled by a model from the wider record. These are here whole. They are summaries that quote their sources briefly; they are cited for sequence and figures and never quoted as his words.
- **An index of the shareholder letters**, 1971 to 2024, and the Thanksgiving letter of November 2025: 1,643 passages. For each passage this copy holds the counts of its words (so search finds it by its full wording), its opening sentence or two, and a link to the original. **It does not hold the full text of the letters.** They are copyright Warren E. Buffett, and they are free to read at [berkshirehathaway.com](https://www.berkshirehathaway.com/letters/letters.html).
- **An index of Charlie Munger's Wesco letters**, 1983 to 1990, on the same terms, always attributed to Munger.

About one word in ten of the letters appears here as the openings of passages. Quotations inside the wiki pages repeat about another 7%, none of them longer than about 80 words.

## Ways to read

| Mode | What it does | Needs an AI |
|---|---|---|
| Search | Type keywords; the page lists the passages it finds | no |
| Story | Twelve of his own stories retold for a child of eight to ten, with narration | no |
| Portfolio | What Berkshire held in common stocks at each year end, with each holding's share: 1977 to 2021 from the tables in the letters, 2022 on from Berkshire's Form 13F filings with the SEC, with what changed from one year to the next. List what you own to have it read by his principles | no for his holdings; yes to read yours |
| Current market | Questions investors are asking this month, put to the record | no (search); yes for a written answer |
| Ask | A question, answered from the record with notes | yes |
| Two eras | One question, answered as of two dates | yes |
| Challenge | State an investment idea and have it tested against the record | yes |

Two eras and Challenge each open on a page that says what the mode is for and offers questions to try.

Reading and searching need no AI at all. Type a question in English keywords and the page searches the record in your browser and lists what it finds: the compiled pages first, which can be read whole, then the passages of the letters. That is a list of passages, not a written answer; for an answer, connect an AI. The contents, the years, the stories and their audio also open without one.

Two eras leaves the wiki pages closed on purpose, so that hindsight cannot leak in. In this copy, where the letters are openings only, that leaves it little to read and its answers will be thin. It works properly once you have fetched the letters (see below).

## Connect your AI

Answers are composed by a model you bring. Press **Connect your AI** on the cover, pick a provider, paste a key and press Test.

None of the providers below has been tested with a real key yet; the connection was tested against a local stand-in that speaks the same format. Listed: Anthropic (Claude), OpenAI, DeepSeek, Alibaba Qwen (DashScope), Moonshot (Kimi), Zhipu GLM, Doubao (Volcengine Ark), SiliconFlow, OpenRouter, Google Gemini, and Ollama or LM Studio on your own computer. "Other" takes any address that speaks the OpenAI chat-completions format.

- Your key is sent only to the address shown in the dialog. You can keep it for the current tab only. If you save it, it stays in your browser's local storage, which any other page on the same address (yalili8521.github.io) could read, so use a key with a spending limit.
- Your questions, and the passages found for them, go to the service you chose.
- Some services refuse requests that come straight from a web page. The Test button says so plainly. OpenRouter is the route most likely to work. For a model on your own computer, Ollama needs `OLLAMA_ORIGINS` set to this site's address, LM Studio has a CORS switch in its server settings, and your browser may ask you to let this site reach your local network.

## No API key: hand it to your own agent

If you use an AI agent that can run commands on your computer (Claude Code, Codex, Cursor and the like), you need no key at all. Open **Connect your AI**: the first of the two ways there is a text for your own agent. Copy it and paste it to your agent. It clones this repository and searches it from the command line:

```
python mcp/server.py --guide
python mcp/server.py --search "coca-cola moat" --kind letter --year-to 1990
python mcp/server.py --page coca-cola
```

You then ask your questions in your agent's own window: the answers do not appear in the book. A chat window that cannot run commands cannot do this.

Tried once, on 2026-12-04, with a Claude agent that was given only that text and a local copy of this repository: every command ran first time, it answered from the record with passage ids, and it said plainly when the record had nothing. Other agents have not been tried.

## Two ways to use it

**The website** is the careful version. It opens in a browser, needs nothing installed, and holds no source document: the wiki pages, an index of the letters, and the opening of each passage with a link to the original.

**Your own copy** is the full version, for people who like to run things themselves with their own API key. You clone this repository and run two scripts. They download the source documents from where they are published to your own computer and fit them to the index, so your local copy can quote the letters, the talks, the interviews and the rest at length. The repository itself still holds none of that text.

## Build the full version yourself

You need Python 3.9 or later and one package for the PDF files.

```
git clone https://github.com/yalili8521/berkshire-record
cd berkshire-record
pip install pypdf
python fetch_letters.py
python fetch_sources.py
python -m http.server 8792
```

Then open http://localhost:8792 and connect your AI as on the website.

- `fetch_letters.py` gets the shareholder letters of 1977 to 2024 and the 2025 Thanksgiving letter from berkshirehathaway.com: about fifty requests, one a second.
- `fetch_sources.py` gets the rest from the third-party copies listed in [SOURCES.md](SOURCES.md): the 1971 to 1976 letters, Charlie Munger's Wesco letters, the Owner's Manual, the Fortune essays, the university talks, the CNBC interviews and the meeting notes. About sixty requests, one a second.
- Both keep what they download in `.letters-cache/`, so a second run is quick, and both take `--dry-run` to report without changing anything.

How the text is lined up without being shipped: for every passage the repository holds the counts of its words, its length, and either its opening (letters) or a fingerprint of its first forty letters (everything else). A script finds that opening in what you downloaded, cuts the passage, and keeps it only if its words match the counts by 90% or more. A passage that does not match is left out. It is never guessed.

What to expect, from a full run on 2026-12-04: 3,090 of the 3,108 source passages were filled. 3,018 were identical to the originals this project was built from, 57 differed by under 3% in length, and 15 by 3% to 8%, nearly all in the 1971 to 1976 letters. Hosts change and some refuse scripts, so your numbers may differ; the scripts report every document they could not read.

What you build is for your own reading. These documents belong to their authors and publishers (see [NOTICE.md](NOTICE.md)): please do not publish the filled copy.

The Buffett Partnership letters of 1957 to 1970 are not fetched. The copies in circulation carry a request not to post them.

## Use it from an AI app (MCP)

`mcp/server.py` gives any app that speaks the Model Context Protocol the same search and wiki pages the book uses. It needs Python 3.9 or later and nothing else, and it reads whatever your local copy holds: the index and excerpts as cloned, or the whole text after the two fetch scripts.

```
claude mcp add berkshire-record -- python berkshire-record/mcp/server.py
```

Claude Desktop, Cursor and Cherry Studio take the same command in their MCP settings. Tools: `search_buffett_corpus`, `read_wiki_page`, `buffett_voice_guide`. Prompt: `answer_from_the_record`. The search uses the keyword index by default; with the vector store built (below), it also takes `mode: "dense"` or `mode: "hybrid"`.

## Vector search (dense and hybrid retrieval)

The website searches with a keyword index (BM25) in the browser and needs no server. A local copy can also search by meaning: every passage is embedded with an open model and stored in PostgreSQL with pgvector, and the MCP server's search takes a `mode`:

| mode | How it ranks | Needs |
|---|---|---|
| `bm25` (default) | Keyword index, the same one the website uses | Nothing |
| `dense` | Nearest passages to the question's embedding, HNSW index on cosine distance | The vector store |
| `hybrid` | Both rankings merged by reciprocal rank fusion (K = 60) | The vector store |

Design:

- **Embeddings**: `BAAI/bge-small-en-v1.5` (384 dimensions) through fastembed, which runs it with ONNX on the CPU. No API key; the weights download once from Hugging Face. Passages are embedded as their title and text, cut at the model's 512 tokens; questions get the model's retrieval instruction.
- **Store**: one PostgreSQL table with a `vector(384)` column and an HNSW index (`vector_cosine_ops`). Filters (kind, years) run in SQL. Any PostgreSQL with pgvector works: set `BERKSHIRE_RECORD_DB=postgresql://...`. For a machine without PostgreSQL, `pg/` runs one locally with nothing to install system-wide: PGlite is PostgreSQL compiled to WebAssembly, with pgvector built for it, and it speaks the ordinary PostgreSQL protocol, so the Python side is the same as against any other server.
- **Freshness**: the store records the hash of the corpus file it was built from, and a search refuses to run against vectors from another state of the corpus (for example vectors built before `fetch_letters.py`).
- **What is embedded**: whatever your copy holds. As cloned, a letter passage is only its opening, so dense search over the letters is weak; after `fetch_letters.py` the letters are embedded in full. The vectors stay on your machine and are not part of this repository.

Build it (Python 3.10 or later and Node 20 or later; Windows commands, the same on a Mac with `.venv/bin/python`):

```
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements-rag.txt
npm install --prefix pg
npm start --prefix pg
```

Leave that running, and in a second terminal:

```
.venv\Scripts\python -m rag.build_vectors
.venv\Scripts\python mcp/server.py --search "why did he buy a candy company" --mode hybrid
.venv\Scripts\python tests/test_rag.py
```

Building takes a few minutes on a laptop CPU. To use the letters in full, run `fetch_letters.py` first (see above), then build.

### How well it retrieves

[`eval/`](eval/README.md) measures BM25, dense and hybrid retrieval on 100 questions, each labeled with the letter passage that answers it. The labels come from the record (the wiki's quotations, checked word for word against the passage they cite), the questions were written blind to the corpus and to every retriever, and the metrics and pass bars were committed before the first scored run.

In short, with the letters in full: hybrid and BM25 are level at the top of the list (MRR@10 0.417 and 0.416), hybrid reaches further down (the answer passage in its top 100 for 93 questions against 86), and dense search alone trails (MRR@10 0.325). Neither dense nor hybrid passed the bar for beating BM25, and the HNSW index at its default search breadth missed the 95% bar for matching an exact scan (92.1%; 99.1% at the breadth the rankings use). The first run had a bug that made dense search scan the table instead of using the index; it was fixed and both runs are reported. Full results: [eval/README.md](eval/README.md#results).

The website keeps the keyword index: it runs in the browser with no server, and on these questions vector search did not beat it.

## Rights

The shareholder letters are copyright Warren E. Buffett. This repository does not reproduce them: it holds an index, the opening of each passage, and links to the originals. The Wesco letters are Charlie Munger's and are handled the same way. The wiki pages were compiled by an AI model as summaries that quote their sources briefly and name them. The stories and the code were written for this project. The software is under the MIT licence; the content is not. [NOTICE.md](NOTICE.md) says what is whose. If you hold rights in something here and want it changed or removed, open an issue and it will be dealt with promptly.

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

| Mode | What it does |
|---|---|
| Ask | A question, answered from the record with notes |
| Replay | Stand in the year before one of 28 decisions and see only what was known then |
| Two eras | One question, answered as of two dates |
| Red-team | Test an investment thesis against the record |
| Portfolio | List what you own and see how his stated principles read it |
| Story | Twelve of his own stories retold for a child of eight to ten, with narration |
| Current market | Questions investors are asking this month, put to the record |

Reading needs no AI at all: the contents, the years, the stories and their audio all open without one.

Replay and Two eras leave the wiki pages closed on purpose, so that hindsight cannot leak in. In this copy, where the letters are openings only, that leaves them little to read and their answers will be thin. They work properly once you have fetched the letters (see below).

## Connect your AI

Answers are composed by a model you bring. Press **Connect your AI** on the cover, pick a provider, paste a key and press Test.

None of the providers below has been tested with a real key yet; the connection was tested against a local stand-in that speaks the same format. Listed: Anthropic (Claude), OpenAI, DeepSeek, Alibaba Qwen (DashScope), Moonshot (Kimi), Zhipu GLM, Doubao (Volcengine Ark), SiliconFlow, OpenRouter, Google Gemini, and Ollama or LM Studio on your own computer. "Other" takes any address that speaks the OpenAI chat-completions format.

- Your key is sent only to the address shown in the dialog. You can keep it for the current tab only. If you save it, it stays in your browser's local storage, which any other page on the same address (yalili8521.github.io) could read, so use a key with a spending limit.
- Your questions, and the passages found for them, go to the service you chose.
- Some services refuse requests that come straight from a web page. The Test button says so plainly. OpenRouter is the route most likely to work. For a model on your own computer, Ollama needs `OLLAMA_ORIGINS` set to this site's address, LM Studio has a CORS switch in its server settings, and your browser may ask you to let this site reach your local network.

## The whole text, on your own machine

If you want answers that quote the letters at length, fetch the letters yourself. One script downloads them from berkshirehathaway.com to your computer and fills each passage in your local copy:

```
git clone https://github.com/yalili8521/berkshire-record
cd berkshire-record
pip install pypdf
python fetch_letters.py
python -m http.server 8792
```

Then open http://localhost:8792. The script makes about fifty requests, one a second, and checks every passage it fills against the word counts in the index, so a passage is either the right text or left as an excerpt. The 1971 to 1976 letters and the Wesco letters stay as excerpts, because Berkshire does not host them. The filled copy is for your own reading: please do not publish it.

## Use it from an AI app (MCP)

`mcp/server.py` gives any app that speaks the Model Context Protocol the same search and wiki pages the book uses. It needs Python 3.9 or later and nothing else, and it reads whatever your local copy holds: the index and excerpts as cloned, or the whole text after `fetch_letters.py`.

```
claude mcp add berkshire-record -- python berkshire-record/mcp/server.py
```

Claude Desktop, Cursor and Cherry Studio take the same command in their MCP settings. Tools: `search_buffett_corpus`, `read_wiki_page`, `buffett_voice_guide`. Prompt: `answer_from_the_record`.

## Rights

The shareholder letters are copyright Warren E. Buffett. This repository does not reproduce them: it holds an index, the opening of each passage, and links to the originals. The Wesco letters are Charlie Munger's and are handled the same way. The wiki pages were compiled by an AI model as summaries that quote their sources briefly and name them. The stories and the code were written for this project. If you hold rights in something here and want it changed or removed, open an issue and it will be dealt with promptly.

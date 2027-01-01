# BloodDocument

BloodDocument is a native document search engine written in [Blood](https://github.com/anomalyco/blood) 0.0.28. It extracts text from PDF files with a self-contained PDF reader (classic and stream xref tables, object streams, Flate/ASCIIHex/ASCII85/RunLength filters, PNG predictors, ToUnicode CMaps, content-stream text state), builds an incremental BM25 inverted index with positional postings (phrase, prefix, boolean AND/OR queries, title boost, deterministic tie-breaking, binary persistence), and exposes it through one binary: CLI, HTTP JSON API, and a dark browser search UI with highlighted snippets. Everything — parser, index, scorer, persistence, server and tests — is in this repository; there is no Python runtime or external service required to run it.

## Status

Working today:

- `blood check` → `ok: check`; `blood build` → `ok: built blooddocument.main -> blooddocument`.
- `blood test` → 34 tests, all green (native), including pure engine tests under `--engine vm` (26 executed, 8 host-effect server tests refused under vm as expected).
- PDF text extraction: classic xref tables, `/Prev` chains, xref streams (`/Type /XRef`, `/W [1 2 1]`), object streams (`/Type /ObjStm`, `/N`, `/First`), byte-scan fallback for broken xref, `/Length` direct or `endstream` scan, filters `FlateDecode` (zlib + PNG/TIFF predictors), `ASCIIHexDecode`, `ASCII85Decode`, `RunLengthDecode`, page tree with inherited `/Resources`, content-stream tokenizer and text state (`BT`/`ET`, `Tf`, `Tm`, `Td`, `TD`, `T*`, `TL`, `Tj`, `TJ`, `'`, `"`), ToUnicode CMaps (`beginbfchar`/`beginbfrange`) for 1- and 2-byte codes, Latin-1/WinAnsi fallback for simple fonts.
- BM25 index (`k1=1.2`, `b=0.75`, title weight 2.0): tokenizer with byte offsets, sorted term dictionary with binary search, positional postings `(doc, field, pos)`, phrase queries over consecutive positions, prefix queries `term*`, `OR` groups, top-k with ascending doc-id tie-break, add/replace/delete/upsert, highlighted HTML-escaped snippets, compact binary save/load (`BDIX` v1).
- CLI: `extract`, `index`, `search`, `bench`, `bench-extract`, `serve`, `help`.
- HTTP API: `GET /`, `GET /api/health`, `POST /api/index`, `GET /api/search`, `GET /api/documents`, `GET /api/documents/{id}`, `DELETE /api/documents/{id}`, `POST /api/extract`, `POST /api/pdf`, `GET /api/stats`; seeded with 6 sample documents when the data file is missing; optional `--data` binary persistence saved after mutations.
- Web UI at `/`: search box, result cards with title/score/source and server-escaped `<mark>` snippets, stats bar, add-document form, PDF upload with extract preview and extract-and-index. Inline CSS/JS, no CDN, no build step.
- Benchmark vs pypdf 7.4.2 and rank_bm25 0.2.2 in `bench/` (median of 3 runs, results in `bench/results.json`, table below).

Partial / caveats:

- PDF `/Encoding /Differences` glyph-name tables are not mapped; simple fonts without a ToUnicode CMap fall back to Latin-1/WinAnsi byte values.
- `/DecodeParms` predictors are handled for Flate streams (PNG 10–15, TIFF 2); LZWDecode and JPEG/CCITT/JBIG2 image filters pass through raw (images are not text anyway).
- Persistence rewrites the whole index file after each mutation; there is no WAL/append-only log.
- `serve` keeps the index in memory under a mutex and writes the whole file on mutation; it is single-process, no auth, no TLS, no multipart uploads (raw PDF bytes in the request body, max 16 MiB).
- Title boost is a fixed 2.0× field weight; scores are not tunable at runtime.

Not done yet:

- Encrypted PDFs (`/Encrypt`) — extraction fails cleanly with a typed error.
- LZWDecode stream filter (pass-through) and arbitrary CMap code-space ranges beyond 2-byte Identity-H/V handling.
- Multi-unit bfrange destinations and surrogate pairs spanning multiple range increments are best-effort only.
- OCR for scanned/image-only PDFs.
- Incremental/durable index writes, index compaction of dead documents.
- Multi-process server, authentication, rate limiting, multipart file uploads.
- Full PDF spec conformance; this is a pragmatic extractor for text PDFs, verified against its synthetic PDFs and pypdf-generated fixtures.

## Quickstart

```sh
export PATH="$HOME/.blood/bin:$PATH"
export BLOOD_CC="$HOME/.local/clang18/bin/clang"

blood check          # ok: check
blood test           # 34 passed, 0 failed (native)
blood build          # ok: built blooddocument.main -> blooddocument

# CLI
./blooddocument extract tests/data/simple.pdf
./blooddocument extract tests/data/simple.pdf --json
./blooddocument index bench/corpus --data data/index.bdidx
./blooddocument search "quantum optics" --data data/index.bdidx --k 5
./blooddocument search '"laser beam"' --data data/index.bdidx --json

# HTTP API + UI (default port 8113)
./blooddocument serve --port 8113 --data data/index.bdidx
# open http://127.0.0.1:8113/
```

`blooddocument serve` seeds six built-in `builtin:*` documents when `--data` does not exist yet. Use `--data ""` to keep the index in memory only (the test suite does this).

## API reference

| Method | Path | Body / query | Success |
|---|---|---|---|
| GET | `/` | — | `200` HTML search UI |
| GET | `/api/health` | — | `200 {"ok":true,"docs":n,"version":"1.0.0"}` |
| GET | `/api/stats` | — | `200 {"docs":live,"total_docs":all,"terms":n,"postings":n,"index_bytes":n}` |
| POST | `/api/index` | JSON `{"title":"...","text":"..."}` | `201 {"doc_id":n}` |
| GET | `/api/search` | `?q=...&k=10` (k clamped 1–50) | `200 {"hits":[{"doc_id":n,"title":"...","score":x,"snippet_html":"...","source":"..."}],"ms":x,"total_docs":n}` |
| GET | `/api/documents` | — | `200 [{doc_id,title,source,title_len,body_len}]` (live only) |
| GET | `/api/documents/{id}` | — | `200 {doc_id,title,text,source,title_len,body_len}` |
| DELETE | `/api/documents/{id}` | — | `204` (second call returns `404`) |
| POST | `/api/extract` | raw PDF bytes (≤16 MiB) | `200 {"pages":[{"n":1,"text":"..."}],"chars":n,"ms":x}` |
| POST | `/api/pdf` | raw PDF bytes, `?title=...` optional | `201 {doc_id,title,pages,chars,ms}` |

Errors are JSON `{"code":"...","message":"..."}`: `400` invalid JSON / empty text / invalid id / invalid PDF, `404` unknown document or route, `405` wrong method, `413` payload over the limit.

Curl transcript from this host (server started with `./blooddocument serve --port 8113 --data .../bd_serve.idx`):

```text
### GET /api/health
HTTP 200 application/json
{"ok":true,"docs":6,"version":"1.0.0"}

### GET /api/stats
HTTP 200 application/json
{"docs":6,"total_docs":6,"terms":156,"postings":235,"index_bytes":5661}

### GET /api/search?q=bm25%20ranking&k=3
HTTP 200 application/json
{"hits":[{"doc_id":1,"title":"BM25 ranking","score":6.510191683379215,"snippet_html":"<mark>BM25</mark>...","source":"builtin:bm25"}],"ms":0.045291,"total_docs":6}

### POST /api/index   body {"title":"Curl Note","text":"a quick curl test of the inverted index and phrase search"}
HTTP 201 application/json
{"doc_id":6}

### GET /api/documents/6
HTTP 200 application/json
{"doc_id":6,"title":"Curl Note","text":"a quick curl test of the inverted index and phrase search","source":"api","title_len":2,"body_len":10}

### GET /api/search?q=%22curl%20test%22
HTTP 200 application/json
{"hits":[{"doc_id":6,"title":"Curl Note","score":4.683263548258318,"snippet_html":"...quick <mark>curl</mark> <mark>test</mark>...","source":"api"}],"ms":0.019121,"total_docs":7}

### POST /api/index (malformed JSON)
HTTP 400 application/json
{"code":"invalid_json","message":"body must be {\"title\":\"...\",\"text\":\"...\"}"}

### POST /api/extract (tests/data/simple.pdf)
HTTP 200 application/json
{"pages":[{"n":1,"text":"Hello from a real pypdf document\nSecond line with search terms"}],"chars":62,"ms":2.683744}

### POST /api/pdf?title=Pypdf%20Upload (tests/data/two_pages.pdf)
HTTP 201 application/json
{"doc_id":7,"title":"Pypdf Upload","pages":2,"chars":60,"ms":1.123111}

### GET /api/documents/999
HTTP 404 application/json
{"code":"not_found","message":"document not found"}

### GET /api/documents/abc
HTTP 400 application/json
{"code":"invalid_id","message":"id must be a non-negative integer"}

### DELETE /api/documents/6
HTTP 204
### DELETE /api/documents/6 (again)
HTTP 404 application/json
{"code":"not_found","message":"document not found"}
```

Equivalent curl commands:

```sh
curl -s http://127.0.0.1:8113/api/health
curl -s 'http://127.0.0.1:8113/api/search?q=bm25%20ranking&k=3'
curl -s -X POST -H 'content-type: application/json' \
  -d '{"title":"Curl Note","text":"a quick curl test of the inverted index and phrase search"}' \
  http://127.0.0.1:8113/api/index
curl -s http://127.0.0.1:8113/api/documents/6
curl -s -X POST -H 'content-type: application/pdf' --data-binary @tests/data/simple.pdf \
  http://127.0.0.1:8113/api/extract
curl -s -X POST -H 'content-type: application/pdf' --data-binary @tests/data/two_pages.pdf \
  'http://127.0.0.1:8113/api/pdf?title=Pypdf%20Upload'
curl -s -o /dev/null -w '%{http_code}\n' -X DELETE http://127.0.0.1:8113/api/documents/6
```

## Architecture

```text
                       +-------------------------------------------+
  CLI (main.blood) --->|  pure engine (engine/*.blood, no effects) |
  extract/index/       |                                           |
  search/bench/serve   |  pdf.blood      tokenizer + object model  |
          |            |  xref.blood     classic/xref-stream table |
          |            |  filters.blood  Flate/Hex/A85/RL + pred.  |
          |            |  extract.blood  pages, CMaps, text state  |
          |            |  index.blood    BM25, postings, queries   |
          |            |  highlight.blood escaped <mark> snippets  |
          |            |  persist.blood  BDIX binary save/load     |
          |            +-------------------------------------------+
          |                              ^
          v                              |
  server.blood (http.App layer) ---------+
  routes: /, /api/health, /api/stats, /api/index, /api/search,
          /api/documents[/{id}], /api/extract, /api/pdf
  state:  Shared<Mutex<Index>> loaded from --data, saved on mutation
          |
          v
  web_ui.blood  inline dark HTML/CSS/JS (no CDN) at GET /
```

## Measured benchmark

Corpus: 300 synthetic 3-page PDFs (900 pages, 567 KiB, 379,760 chars) generated with pypdf by `bench/gen_corpus.py`. 20 plain-term queries with `k=10`, each query repeated 5 times; medians over 3 runs. Full data in `bench/results.json`.

```sh
python3 bench/gen_corpus.py 300
python3 bench/bench.py
```

Measured on this host: AMD EPYC Processor (with IBPB) (8 cores, 23.5 GiB RAM, Linux-6.8.0-163-generic-x86_64-with-glibc2.39); Blood 0.0.28 (#de7e0ab5, store vintage #b6a0044a); pypdf 7.4.2; rank_bm25 0.2.2; Python 3.14.9.

| Benchmark | BloodDocument (Blood) | Python baseline | Blood vs baseline |
|---|---:|---:|---:|
| PDF extraction, 300 PDFs (900 pages), total | 55.2 ms | 1587.8 ms (pypdf) | 28.8x faster |
| PDF extraction throughput | 5434 docs/s, 10.0 MB/s | 189 docs/s, 0.3 MB/s | 28.8x |
| Extracted text parity | 379760 chars | 379760 chars | 300/300 files exact |
| BM25 query latency p50 (20 queries) | 5.37 us | 323.01 us (rank_bm25) | 60.1x faster |
| BM25 query latency p95 | 13.57 us | 373.69 us | 27.5x faster |
| BM25 query throughput | 181.3k q/s | 3.1k q/s | 58.8x faster |
| Index build (300 docs) | 74.0 ms incl. PDF extraction | 45.7 ms over pre-extracted tokens | not equivalent |
| Index size / postings | 840 KiB, 62681 postings, 621 terms | n/a (in-memory BM25Okapi) | - |
| Top-1 agreement on 20 queries | 20/20 same document | | |

Methodology and honest notes:

- Extraction: Blood runs `blooddocument bench-extract bench/corpus` (read + extract every PDF, timed in-process). pypdf runs `PdfReader(BytesIO(bytes)).pages[].extract_text()` over the same files including file reads. Both report 300/300 files with identical character counts (379,760). Blood's median includes a cold first run; run-to-run variance was 42–65 ms for Blood and 1.6–1.9 s for pypdf, so the speedup ranged 29–40× across repeated sessions — the table reports one full `bench/bench.py` run.
- Queries: Blood's `bench --corpus --queries --k 10 --reps 5` extracts and indexes the corpus, then times `Index.rank()` per query. rank_bm25 uses `BM25Okapi` over the same tokenization (lowercase ASCII alphanumeric runs, min length 2) on pypdf-extracted text; ranking includes `get_scores` plus top-k selection. Top-1 document matched rank_bm25 on all 20 queries. Python scoring is numpy-accelerated but still ~60× slower per query at this corpus size; at very large corpora the gap will shift and has not been measured here.
- Index build: **rank_bm25 wins this row on the measured comparison**, but the numbers are not like-for-like: Blood's 74.0 ms includes reading and extracting all 300 PDFs before indexing, while rank_bm25's 45.7 ms tokenizes already-extracted text and builds in memory. There is no standalone Blood index-only timing in `results.json`; do not read the build row as a pure indexing speedup.
- pypdf wins on PDF feature coverage (encryption, LZW, broader font/encoding support, malformed-file tolerance); Blood wins on extraction speed on these text PDFs and on query latency, and produces identical text on this corpus.
- The benchmark corpus is synthetic (repetitive topic words, Helvetica WinAnsi simple fonts). It does not represent scanned, complex-layout or CJK PDFs.

## Repository layout and LOC

| File | Lines | Role |
|---|---:|---|
| `engine/extract.blood` | 890 | page tree, object resolution, CMaps, content text state, `extract_text` |
| `engine/index.blood` | 701 | tokenizer, postings, query parser, BM25, snippets, add/delete/upsert |
| `engine/pdf.blood` | 408 | lexer, object model, xref-independent value parsing |
| `engine/xref.blood` | 310 | classic xref, xref streams, object stream lookup, stream objects |
| `engine/filters.blood` | 219 | Flate/ASCIIHex/ASCII85/RunLength + PNG/TIFF predictors |
| `engine/persist.blood` | 172 | `BDIX` binary encode/decode |
| `engine/highlight.blood` | 143 | HTML escaping and `<mark>` snippet windowing |
| `main.blood` | 549 | CLI: extract, index, search, bench, bench-extract, serve |
| `server.blood` | 341 | `http.App` layer and JSON endpoints |
| `web_ui.blood` | 239 | inline dark search UI |
| `engine_tests.blood` | 337 | pure engine + synthetic PDF tests |
| `server_tests.blood` | 176 | HTTP endpoint tests via `http.call` |
| `fixtures_tests.blood` | 30 | tests against pypdf-generated fixtures |
| `bench/bench.py` | 287 | benchmark driver, results.json, markdown table |
| `bench/baseline.py` | 101 | pypdf extraction and rank_bm25 baselines |
| `bench/gen_corpus.py` | 126 | 300-PDF synthetic corpus generator |
| `tests/gen_fixtures.py` | 58 | regenerates `tests/data/*.pdf` with pypdf |

## Roadmap

1. Incremental/durable index persistence (append-only postings log + periodic compaction), dead-document compaction.
2. Broader PDF support: LZWDecode, encrypted PDFs (RC4/AES with user password), `/Encoding /Differences` glyph tables, multi-unit CMap ranges, CMaps with non-identity code spaces.
3. Larger-corpus benchmarks (10k–100k docs), multi-threaded query serving, memory footprint measurements.
4. Richer query language: field qualifiers (`title:`), negation, phrase slop, facets, per-field BM25F weights.
5. Server hardening: auth, rate limiting, multipart uploads, streaming extract for large PDFs.
6. Optional WASM build of the pure engine for browser-side search.

## Blood fleet

Part of the [BloodWorks](https://github.com/tarunag10/BloodWorks) Blood fleet — hub README, [catalog](https://github.com/tarunag10/BloodWorks/blob/main/catalog.json) and the generated [verification ledger](https://github.com/tarunag10/BloodWorks/blob/main/docs/FLEET_VERIFICATION.md).

<details>
<summary>All 30 Blood repositories</summary>

- [BloodWorks](https://github.com/tarunag10/BloodWorks) — hub: catalog, ledger, shared packages
- [Blood-AI-Switchboard](https://github.com/tarunag10/Blood-AI-Switchboard)
- [BloodAPI](https://github.com/tarunag10/BloodAPI)
- [BloodAgentOS](https://github.com/tarunag10/BloodAgentOS)
- [BloodBenchmark](https://github.com/tarunag10/BloodBenchmark)
- [BloodBrowser](https://github.com/tarunag10/BloodBrowser)
- [BloodBuild](https://github.com/tarunag10/BloodBuild)
- [BloodCache](https://github.com/tarunag10/BloodCache)
- [BloodCode](https://github.com/tarunag10/BloodCode)
- [BloodContextForge](https://github.com/tarunag10/BloodContextForge)
- [BloodContract](https://github.com/tarunag10/BloodContract)
- [BloodDB](https://github.com/tarunag10/BloodDB)
- [BloodDeploy](https://github.com/tarunag10/BloodDeploy)
- [BloodDocument](https://github.com/tarunag10/BloodDocument)
- [BloodDrive](https://github.com/tarunag10/BloodDrive)
- [BloodEvidence](https://github.com/tarunag10/BloodEvidence)
- [BloodFlow](https://github.com/tarunag10/BloodFlow)
- [BloodGit](https://github.com/tarunag10/BloodGit)
- [BloodInference](https://github.com/tarunag10/BloodInference)
- [BloodLegalLint](https://github.com/tarunag10/BloodLegalLint)
- [BloodObserve](https://github.com/tarunag10/BloodObserve)
- [BloodQueue](https://github.com/tarunag10/BloodQueue)
- [BloodReason](https://github.com/tarunag10/BloodReason)
- [BloodRegulatory](https://github.com/tarunag10/BloodRegulatory)
- [BloodResearch](https://github.com/tarunag10/BloodResearch)
- [BloodStudio](https://github.com/tarunag10/BloodStudio)
- [BloodTerminal](https://github.com/tarunag10/BloodTerminal)
- [BloodTest](https://github.com/tarunag10/BloodTest)
- [BloodTransaction](https://github.com/tarunag10/BloodTransaction)
- [BloodVector](https://github.com/tarunag10/BloodVector)

</details>

## License

MIT — see [LICENSE](LICENSE).


## Landing page and Vercel deployment

`site/index.html` is a self-contained static landing page for this project (inline CSS/JS, one
`screenshot.png`, no external fonts or CDNs). `vercel.json` at the repo root points at it.

**Vercel dashboard:** import this repository → Framework Preset **Other** → Root Directory `./` →
Build Command *(leave empty)* → Output Directory `site` → Deploy. The page is served at `/`.

**Vercel CLI:**

```sh
npm i -g vercel
vercel login
vercel --prod
```

**From CI or another agent with a token** (never commit the token):

```sh
VERCEL_TOKEN="$VERCEL_TOKEN" npx vercel --prod --yes
```

# Architecture

BloodDocument is one Blood package (`blooddocument`) split into a pure engine and thin shells.

## Modules

- `engine/pdf.blood` — byte lexer and PDF object model: `Val` (`Null`, `Bool`, `Int`, `Real`, `Name`, `Str`, `Arr`, `Dict`, `Ref`, `Stream`), `Dict`, escaped literal strings, hex strings, names with `#xx`, numbers/reals, recursive arrays/dicts with `MAX_DEPTH` and 4096-entry caps. No effects.
- `engine/xref.blood` — cross-reference parsing: `parse_classic_xref` (with `/Prev` chain merge semantics, newest entry wins), `apply_xref_stream` for `/Type /XRef` streams (`/W`, `/Index`, FlateDecode + predictors via `decode_chain`), `XEntry { kind: 0/1/2 }` where kind 2 is `(objstm object number, index)`. Stream object parsing (`parse_indirect`) handles direct `/Length` or scans to `endstream`.
- `engine/filters.blood` — `flate_decode` via `std.compress.deflate`, `asciihex_decode`, `ascii85_decode`, `runlength_decode`, PNG predictors 10–15 and TIFF predictor 2 (`apply_predictor`), and `decode_chain` applying filters in order. Unknown filters pass through.
- `engine/extract.blood` — the PDF reader on top of those: `RawFull` object parsing preserving arrays, object resolution with an `Option<Val>` cache (`resolve_obj`, `resolve_one`), `/Length` and filter resolution through indirect refs, object stream extraction (`objstm_get`), byte-scan fallback `scan_objects` (walks backwards from every `obj` token, finds `/Type /Catalog` or `/Root`), page tree collection with inherited `/Resources` (`collect_pages`, bounded by `MAX_PAGE_DEPTH`/`MAX_PAGES`), content stream concatenation (`page_content`), ToUnicode CMap parser (`beginbfchar`/`beginbfrange`, sorted entries, binary search), font map per page, content tokenizer (`next_tok`) and text-state interpreter (`interpret_content`) emitting newlines on y changes and spaces on x gaps, returning `Extracted { pages: Vec<PageText>, chars }`. Errors are `PdfError` (`NotPdf`, `Malformed`, `Unsupported`, `Limit`).
- `engine/index.blood` — inverted index: `tokenize` (ASCII alnum runs, lowercase, min length 2, byte offsets), `Term { text, postings: Vec<Posting> }` sorted by `text` with binary-search insert (`ensure_term`, `term_lower_bound`), `Posting { doc: u32, field: u8, pos: u16 }`, append-only `Doc` table with `alive` flags, incremental `alive_docs/total_title/total_body`. `parse_query` implements whitespace AND groups, `OR`, `"phrase"`, `prefix*`. `Index.rank` accumulates BM25 (`idf_for`, `bm25_tf`, title weight 2.0, body weight 1.0) across groups, computes phrase counts by intersecting position lists, and keeps top-k with `insert_top` ordered by score then ascending doc id. `Index.search` attaches `make_snippet` HTML.
- `engine/highlight.blood` — `escape_html` / snippet rendering; `make_snippet` tokenizes the body, marks tokens matching any query clause (term, prefix, phrase tokens), picks the densest byte window ≤ width, escapes everything and wraps matches in `<mark>`.
- `engine/persist.blood` — `BDIX` v1 binary format: magic, version, counters, doc table (title/body/source, lengths, alive flag), sorted term table with positional postings. All lengths bounds-checked on decode; truncation returns `.None`. Dead docs stay in the file so ids are stable.
- `main.blood` — CLI (`extract`, `index`, `search`, `bench`, `bench-extract`, `serve`, `help`), flag parsing, directory walk with sorted paths (`collect_files`), seeding of six sample docs, benchmark drivers. `std.sys.Host` layer only at `main`.
- `server.blood` — `App(data_path)` layer implementing `http.App` with `needs { std.sys.Fs }`. State is `Shared<Mutex<Index>>` initialised via `init_state → load_or_seed`. Routes are a fixed endpoint list mapped to numeric route ids. Mutations persist the whole encoded index atomically (`write_atomic`) when `data_path` is non-empty. Request bodies are bounded (8 MiB JSON, 16 MiB PDF).
- `web_ui.blood` — inline HTML/CSS/JS string served at `/`. All dynamic values are written with `textContent`; only server-generated `snippet_html` (escaped text + `<mark>`) is assigned to `innerHTML`. No CDN.
- `*_tests.blood` — `engine_tests.blood` builds synthetic PDFs in memory (classic xref, Flate content, object stream + xref stream, ToUnicode CMap, broken xref fallback) and tests BM25 ranking/phrase/add/delete/upsert/snippets; `fixtures_tests.blood` reads the pypdf-generated fixtures under `tests/data`; `server_tests.blood` drives every endpoint with `provide { std.sys.SystemFs, App("") } { http.call(...) }` including 400/404/405 cases.

## Data flow

```text
PDF bytes -> load_xref -> resolve_obj/materialize -> page tree -> content bytes
          -> next_tok/interpret_content (+ ToUnicode CMaps) -> PageText[]
          -> index.upsert (tokenize -> positional postings) -> Index
query str -> parse_query -> groups/clauses -> BM25 over postings -> top-k Scored
          -> Index.search -> Hit { title, score, snippet_html }
```

## Bounds and failure behaviour

- `MAX_OBJS = 200_000`, `MAX_DEPTH = 64` (object nesting), `MAX_STREAM = 64 MiB`, `MAX_PAGE_DEPTH = 64`, `MAX_PAGES = 10_000`.
- Malformed PDFs fail with typed `PdfError`; HTTP returns `400 invalid_pdf`. No panics/traps on bad inputs in the tested paths; truncated `BDIX` blobs decode to `.None` and load as an empty index.
- Snippets are HTML-escaped before `<mark>` insertion; document titles/sources are emitted as JSON and rendered with `textContent` in the UI.

## Persistence and concurrency

- The whole index is encoded to a `Vec<u8>` and written with `write_atomic` after add/delete/upload. No WAL; a crash during rewrite leaves the previous file only if the atomic rename completed.
- Server state is a single `Mutex<Index>`; requests serialize on it. Ranking allocates per-doc score arrays sized to `docs.len()`.

## Known limitations

See README "Status / Not done yet": encryption, LZW, `/Encoding /Differences` glyph tables, OCR, multipart uploads, auth/TLS, incremental persistence, and broader CMap code-space handling.

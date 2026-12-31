# Changelog

## 1.0.0 — 2026-12-31

- Rebuilt the engine as a self-contained native document search system in Blood
  0.0.28: PDF reader (classic and stream xref tables, object streams,
  Flate/ASCIIHex/ASCII85/RunLength filters, PNG predictors, ToUnicode CMaps,
  content-stream text state), incremental BM25 inverted index with positional
  postings (phrase, prefix, boolean AND/OR queries, title boost, deterministic
  tie-breaking, binary persistence), HTTP JSON API, dark browser search UI and
  native + VM tests.
- CLI: `extract`, `index`, `search`, `bench`, `bench-extract`, `serve`, `help`.
- HTTP API: `/api/health`, `/api/stats`, `/api/search`, `/api/index`,
  `/api/documents`, `/api/documents/{id}` (GET/DELETE), `/api/extract`,
  `/api/pdf`, and the UI at `/` with seeded built-in documents.
- Added pypdf fixture PDFs, a measured pypdf/rank_bm25 benchmark harness, and
  rewritten README/architecture docs.
- Restored project hygiene files (CHANGELOG, CONTRIBUTING, SECURITY, AGENTS),
  refreshed CI to the new CLI/API with install script pinned to Blood 0.0.28,
  added `blood-lint.json` for the accepted catch-all fallbacks, and added
  Dependabot.

## 0.3.0

- v0.3 native workflows, WASI target, local browser UI and end-to-end adapter
  (superseded by the 1.0.0 rebuild).

## 0.2.0

- Claude-graph/diff/impact and MCP stdio surface (superseded by the 1.0.0
  rebuild).

## 0.1.0

- Initial clause-graph preview kernel.

# Architecture

- `src/model.blood`: typed JSON input, domain records and result contract.
- `src/engine.blood`: pure deterministic domain calculations; no host services.
- `src/main.blood`: bounded file intake, parsing, CLI and serialisation.
- `src/*_tests.blood`: unit, edge-case and JSON interface tests.
- `examples/input.json`: synthetic end-to-end fixture.

Report schema version is 1. Keep stable identifiers; array order is input order and deterministic. The engine never modifies a document, contacts a remote service, makes a legal determination or executes a transaction. Findings report observable or explicitly supplied facts. Exact matches are not evidence of substantive correctness.

The initial algorithms favour simple auditable comparisons. Pairwise scans and reachability loops can cost quadratic or greater time; measure and improve against real workloads before increasing input limits. No hidden shared repository dependency. Domain adapters should be separate from the pure engine.

## Planned extensions
- Format adapters for DOCX/PDF/HTML
- Structured version comparison and indexing
- Template generation and bundle preparation
- Verified redaction and signature candidate detection

## v0.2 API

- `advanced`: Native TXT, conventional OOXML/DOCX main-body and bounded raw PDF extraction; line-position edits; template substitution; literal text redaction; signature candidates; PDF bundling.
- `mcp`: local stdio; no network server, no tool-side file access, no credentials.
- `package.lock`: release-pinned Blood library sources.

DOCX extraction does not cover headers, footnotes or arbitrary namespace prefixes and refuses tracked changes; PDF extraction is font/filter-limited and not OCR. PDF bundling is not an assurance of signatures, metadata removal or attachment safety. Literal removal is NOT PDF/DOCX redaction or protection against remaining sensitive variants. Advanced operations output includes original text by design.

## v0.3 architecture

Atomic exact paragraph edit plan, plus optional local document workflow adapter: single direct-text-run OOXML edits preserving untouched ZIP parts and run properties; PDF raster OCR with Tesseract; explicit display-coordinate region redaction by rendering, blacking out pixels and rebuilding a fresh image-only PDF. Install optional dependencies with `python -m pip install -r requirements-workflows.txt` and Tesseract with English data. PyMuPDF has AGPL/commercial licensing; review before distribution. `python scripts/document_workflow.py --help`.

Complex, multi-run or tracked-change edits are rejected. OCR is unverified, English-only. Region selection is manual and must cover every occurrence; redaction rasterizes all pages, removing searchable text and accessibility structure. No guarantee of automatic sensitive-information discovery. Do not use on signed originals.

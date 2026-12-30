# Changelog

## 0.3.0

Atomic exact paragraph edit plan, plus optional local document workflow adapter: single direct-text-run OOXML edits preserving untouched ZIP parts and run properties; PDF raster OCR with Tesseract; explicit display-coordinate region redaction by rendering, blacking out pixels and rebuilding a fresh image-only PDF. Install optional dependencies with `python -m pip install -r requirements-workflows.txt` and Tesseract with English data. PyMuPDF has AGPL/commercial licensing; review before distribution. `python scripts/document_workflow.py --help`.

- Native and WASI pro entry; local browser interface; SDK and MCP parity.
- Synthetic workflow regression tests, explicit fail-closed bounds and comparative benchmark harness.


## 0.2.0

- Native TXT, conventional OOXML/DOCX main-body and bounded raw PDF extraction; line-position edits; template substitution; literal text redaction; signature candidates; PDF bundling.
- Added native MCP stdio, advanced JSON command, fixtures and protocol smoke tests.

## 0.1.0 - initial preview

- Text inventory (UTF-8 byte counts and logical lines)
- Exact duplicate detection
- Literal case-sensitive search with one-based line locations
- Empty/duplicate identifier and empty-document diagnostics

# BloodDocument

Local, deterministic text document engineering.

An independent experimental CodeCounsel engineering tool written in [Blood](https://github.com/anomalyco/blood). No LLM, external API, database or network connection is required for analysis.

## Implemented in v0.1.0
- Text inventory (UTF-8 byte counts and logical lines)
- Exact duplicate detection
- Literal case-sensitive search with one-based line locations
- Empty/duplicate identifier and empty-document diagnostics

## Implemented in v0.2.0

Native TXT, conventional OOXML/DOCX main-body and bounded raw PDF extraction; line-position edits; template substitution; literal text redaction; signature candidates; PDF bundling.

Every tool now provides local MCP stdio transport using upstream Blood MCP packages, with two available tools: `analyze` and `advanced`.

Supply before/after text, redact literals, template and bindings. Use extract txt|docx|pdf FILE to emit extracted text JSON. Use redact INPUT.json to emit only verified literal-redaction output, and bundle PDF... > NEW.pdf to produce a new bundle. Never overwrite the source.

```sh
blood pkg fetch
blood build -o blooddocument
./blooddocument advanced examples/advanced.json
./blooddocument mcp
```

MCP client configuration (set the path to your built binary):

```json
{"mcpServers": {"blooddocument": {"command": "/absolute/path/blooddocument", "args": ["mcp"]}}}
```

Both MCP tools accept one `payload` field containing a JSON-encoded domain input. The resulting text is JSON. See `examples/input.json` and `examples/advanced.json`; use the matching golden reports to verify output.

**Scope:** DOCX extraction does not cover headers, footnotes or arbitrary namespace prefixes and refuses tracked changes; PDF extraction is font/filter-limited and not OCR. PDF bundling is not an assurance of signatures, metadata removal or attachment safety. Literal removal is NOT PDF/DOCX redaction or protection against remaining sensitive variants. Advanced operations output includes original text by design.

The same binary supports the original v0.1.0 `analyze` input and output unchanged.

## Quick start

Install Blood 0.0.26 and Clang 16+ using the official upstream instructions. The manifest pins the compiler. Then:

```sh
blood check
blood lint
blood test --engine vm
blood test --engine native
blood build -o blooddocument
./blooddocument analyze examples/input.json
bash scripts/smoke.sh ./blooddocument
```

The command reads a caller-supplied UTF-8 JSON file (maximum 1 MiB; regular file, no final-component symlink) and writes a versioned JSON report. The engine limits each top-level record collection to 256 records and reports excess as an input-limit diagnostic. Invalid arguments return 2; invalid input or I/O fails. A report can contain diagnostics even when the command succeeds. Check all diagnostics before relying on results. 

## API

`analyze(Input) -> Report` is the pure Blood engine. `run_json(str)` decodes the input and encodes the report. The public structs in `src/model.blood` define the field names and types. See [input example](examples/input.json) and [architecture](docs/ARCHITECTURE.md).

## Limitations

This is an early preview, not a production legal decision system. Inputs are explicitly structured records or the documented limited extraction inputs; the tool does not infer legal meaning. No performance improvement has been claimed or measured. The Blood compiler is pre-alpha; do not use its unaudited cryptography or TLS in production. Use synthetic or authorised local files; do not commit client material.

## Roadmap
- [ ] Format adapters for DOCX/PDF/HTML
- [ ] Structured version comparison and indexing
- [ ] Template generation and bundle preparation
- [ ] Verified redaction and signature candidate detection

## License

MIT. See [LICENSE](LICENSE). This is an independent project, not affiliated with Anomaly.

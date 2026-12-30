# BloodDocument

Local, deterministic text document engineering.

An independent experimental CodeCounsel engineering tool written in [Blood](https://github.com/anomalyco/blood). No LLM, external API, database or network connection is required for analysis.

## Implemented in v0.1.0
- Text inventory (UTF-8 byte counts and logical lines)
- Exact duplicate detection
- Literal case-sensitive search with one-based line locations
- Empty/duplicate identifier and empty-document diagnostics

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

This is an early preview, not a production legal decision system. Inputs are explicitly structured records; the tool does not infer legal meaning or extract content from proprietary binary formats. No performance improvement has been claimed or measured. The Blood compiler is pre-alpha; do not use its unaudited cryptography or TLS in production. Use synthetic or authorised local files; do not commit client material.

## Roadmap
- [ ] Format adapters for DOCX/PDF/HTML
- [ ] Structured version comparison and indexing
- [ ] Template generation and bundle preparation
- [ ] Verified redaction and signature candidate detection

## License

MIT. See [LICENSE](LICENSE). This is an independent project, not affiliated with Anomaly.

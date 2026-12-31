# Security

BloodDocument is a local-first document engine: a PDF text extractor, BM25
index and a loopback-only HTTP server. Report vulnerabilities privately via the
repository's GitHub security advisories ("Report a vulnerability").

## Scope and hardening

- PDF parsing is bounded and untrusted-input facing: xref/object-stream bounds,
  filter output limits (`MAX_STREAM`), page and character caps, and a 16 MiB
  upload limit on `/api/pdf`. Malformed PDFs return errors rather than panics.
- `serve` binds `127.0.0.1` only and exposes no authentication; do not expose
  the port to untrusted networks without a proxy.
- Index files (`data/*.bdidx`) are local binary snapshots written atomically.
- The CLI accepts only local file paths; symlinks are not followed beyond the
  path given.
- No secrets, credentials or network calls are used by the engine.

## Supported versions

The `main` branch (v1.0.0) is supported. Blood 0.0.28 is required.

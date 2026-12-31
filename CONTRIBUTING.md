# Contributing

```sh
export PATH="$HOME/.blood/bin:$PATH"
export BLOOD_CC="$HOME/.local/clang18/bin/clang"   # Clang 16+
blood pkg fetch
blood check && blood lint
blood test && blood test --engine native
blood build -o blooddocument
bash scripts/smoke.sh ./blooddocument
python3 scripts/api_smoke.py ./blooddocument
```

- Blood source lives in `engine/` (pure domain), `main.blood` (CLI),
  `server.blood` (loopback HTTP API), `web_ui.blood` (UI shell) and the sibling
  `*_tests.blood` suites. Keep the domain pure; host effects stay in the CLI
  and server.
- Every behaviour change needs a test in the matching `*_tests.blood` and, for
  CLI/API surface changes, a smoke assertion in `scripts/`.
- Keep `blood check`, `blood lint` (exit 0) and native tests green before
  pushing to `main`. Update `CHANGELOG.md` and `docs/ARCHITECTURE.md` with the
  change.
- No hidden network access: the server binds loopback only; indexing and
  extraction stay local and deterministic.

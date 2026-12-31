# AGENTS.md

Notes for coding agents working in this repository.

- Toolchain: Blood 0.0.28 (pinned in `package.blood`), Clang 16+.
  `export PATH="$HOME/.blood/bin:$PATH"`.
- Verify: `blood pkg fetch`, `blood check`, `blood lint` (must exit 0),
  `blood test`, `blood test --engine native`, `blood build -o blooddocument`,
  `bash scripts/smoke.sh ./blooddocument`, `python3 scripts/api_smoke.py ./blooddocument`.
- Layout: `engine/` pure PDF + index + ranking modules; `main.blood` CLI +
  HTTP + UI assembly; `server.blood` routes; `web_ui.blood` shell;
  `*_tests.blood` suites; `tests/` fixtures; `bench/` benchmark harness.
- `blood-lint.json` allows a few accepted lint classes (`silent_catch`,
  `empty_catch_swallow`, `clone_in_loop`, `unchecked_hash_mul`,
  `unwired_export`); prefer fixing real warnings when adding code.
- Keep the domain deterministic and side-effect free; do not add hidden
  network access. Update `CHANGELOG.md` with behaviour changes.

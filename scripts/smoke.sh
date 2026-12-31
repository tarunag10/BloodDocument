#!/usr/bin/env bash
# CLI smoke checks for the BloodDocument binary (extraction, indexing, search).
set -euo pipefail
bin="${1:-./blooddocument}"
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT

"$bin" --help > /dev/null

out="$("$bin" extract tests/data/simple.pdf)"
printf '%s' "$out" | grep -q "Hello from a real pypdf document"

"$bin" extract tests/data/simple.pdf --json > "$tmp/extract.json"
python3 - "$tmp/extract.json" <<'PY'
import json, sys
d = json.load(open(sys.argv[1]))
assert d["chars"] > 0 and d["pages"], d
assert "Hello" in d["pages"][0]["text"]
PY

"$bin" index bench/corpus --data "$tmp/idx.bin" > "$tmp/index.log"
grep -q "indexed 300 docs" "$tmp/index.log"

"$bin" search "quantum optics" --data "$tmp/idx.bin" --k 3 --json > "$tmp/search.json"
python3 - "$tmp/search.json" <<'PY'
import json, sys
d = json.load(open(sys.argv[1]))
hits = d["hits"]
assert 0 < len(hits) <= 3, len(hits)
assert hits[0]["score"] >= hits[-1]["score"]
PY

"$bin" search '"laser beam"' --data "$tmp/idx.bin" --k 3 > /dev/null

if "$bin" extract "$tmp/missing.pdf" > /dev/null 2>&1; then echo "missing file accepted" >&2; exit 1; fi
echo "CLI smoke checks passed"

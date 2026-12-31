#!/usr/bin/env python3
"""Measure BloodDocument (native Blood binary) against pypdf + rank_bm25 on the same corpus.

Run with the venv that has pypdf and rank_bm25:
    ~/.hermes/cache/scratch/bench-venv/bin/python bench/bench.py

Writes bench/results.json and prints a markdown table. Medians over 3 runs.
"""
from __future__ import annotations

import argparse
import json
import platform
import statistics
import subprocess
import sys
import time
from datetime import datetime, timezone
from importlib import metadata
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BENCH = ROOT / "bench"
sys.path.insert(0, str(BENCH))

import baseline  # noqa: E402
import gen_corpus  # noqa: E402


def host_info() -> dict:
    cpu = "unknown"
    try:
        for line in Path("/proc/cpuinfo").read_text().splitlines():
            if line.startswith("model name"):
                cpu = line.split(":", 1)[1].strip()
                break
    except OSError:
        pass
    mem_gb = None
    try:
        for line in Path("/proc/meminfo").read_text().splitlines():
            if line.startswith("MemTotal:"):
                mem_gb = round(int(line.split()[1]) / 1024 / 1024, 1)
                break
    except OSError:
        pass
    try:
        blood_version = subprocess.run(["blood", "--version"], capture_output=True, text=True).stdout.strip()
    except OSError:
        blood_version = "unknown"
    return {
        "platform": platform.platform(),
        "machine": platform.machine(),
        "cpu": cpu,
        "cores": platform.osx.cpu_count() if hasattr(platform, "osx") else __import__("os").cpu_count(),
        "mem_gb": mem_gb,
        "python": platform.python_version(),
        "pypdf": metadata.version("pypdf"),
        "rank_bm25": metadata.version("rank_bm25"),
        "blood": blood_version,
        "timestamp_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }


def ensure_corpus(n_docs: int) -> list[Path]:
    corpus = BENCH / "corpus"
    paths = sorted(corpus.glob("*.pdf")) if corpus.exists() else []
    if len(paths) != n_docs:
        print(f"generating {n_docs} PDFs into {corpus} ...", flush=True)
        subprocess.run(
            [sys.executable, str(BENCH / "gen_corpus.py"), str(n_docs)],
            check=True,
        )
        paths = sorted(corpus.glob("*.pdf"))
    return paths


def queries_for(n_queries: int) -> list[str]:
    qs = [f"{t['words'][0]} {t['words'][1]}" for t in gen_corpus.TOPICS]
    while len(qs) < n_queries:
        t = gen_corpus.TOPICS[len(qs) % len(gen_corpus.TOPICS)]
        qs.append(f"{t['words'][2]} {t['words'][3]}")
    return qs[:n_queries]


def median(xs):
    return statistics.median(xs)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--bin", default=str(ROOT / "blooddocument"))
    ap.add_argument("--docs", type=int, default=300)
    ap.add_argument("--queries", type=int, default=20)
    ap.add_argument("--k", type=int, default=10)
    ap.add_argument("--reps", type=int, default=5)
    ap.add_argument("--runs", type=int, default=3)
    args = ap.parse_args()

    binary = Path(args.bin)
    if not binary.exists():
        print(f"missing Blood binary: {binary} (run `blood build` first)", file=sys.stderr)
        return 1

    paths = ensure_corpus(args.docs)
    corpus_bytes = sum(p.stat().st_size for p in paths)
    qs = queries_for(args.queries)
    queries_file = BENCH / "queries.txt"
    queries_file.write_text("\n".join(qs) + "\n")

    print(f"corpus: {len(paths)} PDFs, {corpus_bytes / 1024:.1f} KiB; {len(qs)} queries; runs={args.runs} reps={args.reps}", flush=True)

    # ---------------- extraction: Blood
    blood_ext_runs = []
    for r in range(args.runs):
        out = subprocess.run(
            [str(binary), "bench-extract", str(BENCH / "corpus")],
            capture_output=True, text=True, check=True,
        )
        d = json.loads(out.stdout)
        blood_ext_runs.append(d)
        print(f"blood extract run {r + 1}: {d['total_ns'] / 1e6:.1f} ms, {d['docs_per_s']:.0f} docs/s", flush=True)

    # ---------------- extraction: pypdf
    py_ext_runs = []
    for r in range(args.runs):
        d = baseline.extract_files(paths)
        py_ext_runs.append(d)
        print(f"pypdf extract run {r + 1}: {d['total_ns'] / 1e6:.1f} ms, {d['docs_per_s']:.0f} docs/s", flush=True)
    py_texts = py_ext_runs[-1]["texts"]

    # extraction comparison
    blood_ext = {
        "total_ns_median": int(median([d["total_ns"] for d in blood_ext_runs])),
        "docs_per_s_median": median([d["docs_per_s"] for d in blood_ext_runs]),
        "mb_per_s_median": median([d["mb_per_s"] for d in blood_ext_runs]),
        "files": blood_ext_runs[-1]["files"],
        "bytes": blood_ext_runs[-1]["bytes"],
        "pages": blood_ext_runs[-1]["pages"],
        "chars": blood_ext_runs[-1]["chars"],
        "runs": [{k: d[k] for k in ("total_ns", "docs_per_s", "mb_per_s", "files", "pages", "chars")} for d in blood_ext_runs],
    }
    pypdf_ext = {
        "total_ns_median": int(median([d["total_ns"] for d in py_ext_runs])),
        "docs_per_s_median": median([d["docs_per_s"] for d in py_ext_runs]),
        "mb_per_s_median": median([d["mb_per_s"] for d in py_ext_runs]),
        "files": py_ext_runs[-1]["files"],
        "bytes": py_ext_runs[-1]["bytes"],
        "pages": py_ext_runs[-1]["pages"],
        "chars": py_ext_runs[-1]["chars"],
        "runs": [{k: d[k] for k in ("total_ns", "docs_per_s", "mb_per_s", "files", "pages", "chars")} for d in py_ext_runs],
    }
    bmap = {f["name"]: f["chars"] for f in blood_ext_runs[-1]["per_file"]}
    pmap = {f["name"]: f["chars"] for f in py_ext_runs[-1]["per_file"]}
    diffs = [bmap.get(n, 0) - pmap.get(n, 0) for n in sorted(pmap)]
    char_check = {
        "files": len(diffs),
        "exact_char_matches": sum(1 for d in diffs if d == 0),
        "blood_chars": sum(bmap.values()),
        "pypdf_chars": sum(pmap.values()),
        "max_abs_diff": max((abs(d) for d in diffs), default=0),
        "sample_diffs": [
            {"name": n, "blood": bmap.get(n, 0), "pypdf": pmap.get(n, 0)}
            for n, d in zip(sorted(pmap), diffs) if d != 0
        ][:10],
    }
    print(f"char check: {char_check['exact_char_matches']}/{char_check['files']} exact, "
          f"blood={char_check['blood_chars']} pypdf={char_check['pypdf_chars']}", flush=True)

    # ---------------- BM25: Blood binary (extract+index build, then timed queries)
    blood_q_runs = []
    for r in range(args.runs):
        out = subprocess.run(
            [
                str(binary), "bench",
                "--corpus", str(BENCH / "corpus"),
                "--queries", str(queries_file),
                "--k", str(args.k),
                "--reps", str(args.reps),
            ],
            capture_output=True, text=True, check=True,
        )
        d = json.loads(out.stdout)
        blood_q_runs.append(d)
        print(f"blood query run {r + 1}: p50={d['query_p50_ns'] / 1e3:.2f} us p95={d['query_p95_ns'] / 1e3:.2f} us qps={d['qps']:.0f}", flush=True)

    # ---------------- BM25: rank_bm25 baseline
    bm25, build_info = baseline.bm25_build(py_texts)
    py_q_runs = []
    names = [p.name for p in paths]
    for r in range(args.runs):
        d = baseline.bm25_query_run(bm25, names, qs, args.k, args.reps)
        py_q_runs.append(d)
        print(f"rank_bm25 query run {r + 1}: p50={d['p50_ns'] / 1e3:.2f} us p95={d['p95_ns'] / 1e3:.2f} us qps={d['qps']:.0f}", flush=True)

    blood_q = {
        "p50_ns_median": int(median([d["query_p50_ns"] for d in blood_q_runs])),
        "p95_ns_median": int(median([d["query_p95_ns"] for d in blood_q_runs])),
        "qps_median": median([d["qps"] for d in blood_q_runs]),
        "build_ns_median": int(median([d["build_ns"] for d in blood_q_runs])),
        "index_docs_per_s_median": median([d["index_docs_per_s"] for d in blood_q_runs]),
        "index_bytes": blood_q_runs[-1]["index_bytes"],
        "terms": blood_q_runs[-1]["terms"],
        "postings": blood_q_runs[-1]["postings"],
        "docs": blood_q_runs[-1]["docs"],
        "k": blood_q_runs[-1]["k"],
        "reps": blood_q_runs[-1]["reps"],
        "top1": blood_q_runs[-1]["top1"],
        "runs": [{k: d[k] for k in ("build_ns", "index_docs_per_s", "query_p50_ns", "query_p95_ns", "qps", "index_bytes", "terms", "postings")} for d in blood_q_runs],
    }
    py_q = {
        "p50_ns_median": int(median([d["p50_ns"] for d in py_q_runs])),
        "p95_ns_median": int(median([d["p95_ns"] for d in py_q_runs])),
        "qps_median": median([d["qps"] for d in py_q_runs]),
        "build_ns": build_info["build_ns"],
        "token_count": build_info["token_count"],
        "top1": py_q_runs[-1]["top1"],
        "runs": [{k: d[k] for k in ("p50_ns", "p95_ns", "qps", "total_ns")} for d in py_q_runs],
    }
    b_top1 = [Path(x).name if x else "" for x in blood_q["top1"]]
    p_top1 = py_q["top1"]
    matches = sum(1 for a, b in zip(b_top1, p_top1) if a == b)
    top1_check = {
        "queries": len(qs),
        "matches": matches,
        "blood_top1": b_top1,
        "rank_bm25_top1": p_top1,
    }
    print(f"top-1 agreement: {matches}/{len(qs)}", flush=True)

    results = {
        "host": host_info(),
        "corpus": {
            "docs": len(paths),
            "bytes": corpus_bytes,
            "pages_per_doc": 3,
            "generator": "bench/gen_corpus.py (pypdf synthetic 3-page PDFs)",
        },
        "methodology": {
            "runs": args.runs,
            "reps_per_query": args.reps,
            "k": args.k,
            "queries": len(qs),
            "extraction": "Blood: `blooddocument bench-extract <dir>`; pypdf: PdfReader(BytesIO(bytes)).pages[].extract_text(); both time file read + parse of all 300 PDFs.",
            "index_build": "Blood: `blooddocument bench --corpus` times PDF extraction + indexing; rank_bm25 build is timed over already-extracted pypdf text (tokens only), so build numbers are not equivalent.",
            "queries": "Same 20 plain-term queries; each query repeated `reps` times, per-query mean ns; p50/p95 over queries; medians over 3 runs.",
        },
        "extraction": {"blood": blood_ext, "pypdf": pypdf_ext, "char_check": char_check},
        "bm25": {
            "blood": blood_q,
            "rank_bm25": py_q,
            "top1_check": top1_check,
        },
    }
    (BENCH / "results.json").write_text(json.dumps(results, indent=2) + "\n")

    # ---------------- markdown table
    h = results["host"]
    ex_b, ex_p = blood_ext, pypdf_ext
    q_b, q_p = blood_q, py_q
    ext_speedup = ex_p["total_ns_median"] / ex_b["total_ns_median"] if ex_b["total_ns_median"] else 0
    q_speedup = q_p["p50_ns_median"] / q_b["p50_ns_median"] if q_b["p50_ns_median"] else 0
    lines = []
    lines.append(f"Measured on this host: {h['cpu']} ({h['cores']} cores, {h['mem_gb']} GiB RAM, {h['platform']}); "
                 f"Blood {h['blood'].removeprefix('blood ')}; pypdf {h['pypdf']}; rank_bm25 {h['rank_bm25']}; Python {h['python']}.")
    lines.append("")
    lines.append("| Benchmark | BloodDocument (Blood) | Python baseline | Blood vs baseline |")
    lines.append("|---|---:|---:|---:|")
    lines.append(f"| PDF extraction, 300 PDFs (900 pages), total | {ex_b['total_ns_median'] / 1e6:.1f} ms | {ex_p['total_ns_median'] / 1e6:.1f} ms (pypdf) | {ext_speedup:.1f}x faster |")
    lines.append(f"| PDF extraction throughput | {ex_b['docs_per_s_median']:.0f} docs/s, {ex_b['mb_per_s_median']:.1f} MB/s | {ex_p['docs_per_s_median']:.0f} docs/s, {ex_p['mb_per_s_median']:.1f} MB/s | {ext_speedup:.1f}x |")
    lines.append(f"| Extracted text parity | {char_check['blood_chars']} chars | {char_check['pypdf_chars']} chars | {char_check['exact_char_matches']}/{char_check['files']} files exact |")
    lines.append(f"| BM25 query latency p50 (20 queries) | {q_b['p50_ns_median'] / 1e3:.2f} us | {q_p['p50_ns_median'] / 1e3:.2f} us (rank_bm25) | {q_speedup:.1f}x faster |")
    lines.append(f"| BM25 query latency p95 | {q_b['p95_ns_median'] / 1e3:.2f} us | {q_p['p95_ns_median'] / 1e3:.2f} us | {q_p['p95_ns_median'] / max(q_b['p95_ns_median'], 1):.1f}x faster |")
    lines.append(f"| BM25 query throughput | {q_b['qps_median'] / 1000:.1f}k q/s | {q_p['qps_median'] / 1000:.1f}k q/s | {q_b['qps_median'] / max(q_p['qps_median'], 1):.1f}x faster |")
    lines.append(f"| Index build (300 docs) | {q_b['build_ns_median'] / 1e6:.1f} ms incl. PDF extraction | {q_p['build_ns'] / 1e6:.1f} ms over pre-extracted tokens | not equivalent |")
    lines.append(f"| Index size / postings | {q_b['index_bytes'] / 1024:.0f} KiB, {q_b['postings']} postings, {q_b['terms']} terms | n/a (in-memory BM25Okapi) | - |")
    lines.append(f"| Top-1 agreement on 20 queries | {top1_check['matches']}/{top1_check['queries']} same document | | |")
    table = "\n".join(lines)
    print()
    print(table)
    (BENCH / "results.md").write_text(table + "\n")
    print(f"\nwrote {BENCH / 'results.json'} and {BENCH / 'results.md'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

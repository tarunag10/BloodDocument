#!/usr/bin/env python3
"""Same-algorithm Python baselines for the BloodDocument benchmark.

- PDF text extraction with pypdf 7.4.2 (page-by-page extract_text).
- BM25 ranking with rank_bm25.BM25Okapi over the same tokenisation the Blood index uses
  (lowercase ASCII letter/digit runs, minimum length 2).
"""
from __future__ import annotations

import io
import re
import time
from pathlib import Path

from pypdf import PdfReader

TOKEN_RE = re.compile(r"[A-Za-z0-9]+")


def tokenize(text: str) -> list[str]:
    """Same rule as engine/index.blood tokenize(): ASCII alnum runs, lowercase, len >= 2."""
    return [m for m in (t.lower() for t in TOKEN_RE.findall(text)) if len(m) >= 2]


def extract_files(paths: list[Path]) -> dict:
    """Times read+parse of every PDF with pypdf; returns totals and per-file char counts."""
    t0 = time.perf_counter_ns()
    total_bytes = 0
    total_chars = 0
    total_pages = 0
    per_file = []
    texts = []
    for p in paths:
        data = p.read_bytes()
        total_bytes += len(data)
        reader = PdfReader(io.BytesIO(data))
        chars = 0
        page_texts = []
        for page in reader.pages:
            txt = page.extract_text() or ""
            chars += len(txt)
            page_texts.append(txt)
        total_pages += len(page_texts)
        total_chars += chars
        per_file.append({"name": p.name, "chars": chars, "pages": len(page_texts)})
        texts.append("\n".join(page_texts))
    t1 = time.perf_counter_ns()
    elapsed = (t1 - t0) / 1e9
    return {
        "total_ns": t1 - t0,
        "files": len(paths),
        "bytes": total_bytes,
        "pages": total_pages,
        "chars": total_chars,
        "docs_per_s": len(paths) / elapsed if elapsed > 0 else 0.0,
        "mb_per_s": (total_bytes / 1048576.0) / elapsed if elapsed > 0 else 0.0,
        "per_file": per_file,
        "texts": texts,
    }


def bm25_build(texts: list[str]):
    from rank_bm25 import BM25Okapi

    t0 = time.perf_counter_ns()
    tokenized = [tokenize(t) for t in texts]
    bm25 = BM25Okapi(tokenized)
    t1 = time.perf_counter_ns()
    return bm25, {"build_ns": t1 - t0, "token_count": sum(len(t) for t in tokenized)}


def bm25_query_run(bm25, names: list[str], queries: list[str], k: int, reps: int) -> dict:
    """Runs every query `reps` times; returns per-query mean ns, p50/p95, QPS and top-1 names."""
    qns = []
    top1 = []
    total_ns = 0
    for q in queries:
        q_tokens = tokenize(q)
        t0 = time.perf_counter_ns()
        order = []
        for _ in range(reps):
            scores = bm25.get_scores(q_tokens)
            order = sorted(range(len(scores)), key=lambda i: (-float(scores[i]), i))[:k]
        t1 = time.perf_counter_ns()
        per = (t1 - t0) // reps
        qns.append(per)
        total_ns += per
        top1.append(names[order[0]] if order else "")
    s = sorted(qns)
    n = len(s)
    p50 = s[n // 2] if n else 0
    p95 = s[min(n - 1, (n * 95) // 100)] if n else 0
    qps = n / (total_ns / 1e9) if total_ns > 0 else 0.0
    return {
        "query_ns": qns,
        "p50_ns": p50,
        "p95_ns": p95,
        "qps": qps,
        "top1": top1,
        "total_ns": total_ns,
    }

Measured on this host: AMD EPYC Processor (with IBPB) (8 cores, 23.5 GiB RAM, Linux-6.8.0-163-generic-x86_64-with-glibc2.39); Blood 0.0.28 (#de7e0ab5, store vintage #b6a0044a); pypdf 7.4.2; rank_bm25 0.2.2; Python 3.14.9.

| Benchmark | BloodDocument (Blood) | Python baseline | Blood vs baseline |
|---|---:|---:|---:|
| PDF extraction, 300 PDFs (900 pages), total | 55.2 ms | 1587.8 ms (pypdf) | 28.8x faster |
| PDF extraction throughput | 5434 docs/s, 10.0 MB/s | 189 docs/s, 0.3 MB/s | 28.8x |
| Extracted text parity | 379760 chars | 379760 chars | 300/300 files exact |
| BM25 query latency p50 (20 queries) | 5.37 us | 323.01 us (rank_bm25) | 60.1x faster |
| BM25 query latency p95 | 13.57 us | 373.69 us | 27.5x faster |
| BM25 query throughput | 181.3k q/s | 3.1k q/s | 58.8x faster |
| Index build (300 docs) | 74.0 ms incl. PDF extraction | 45.7 ms over pre-extracted tokens | not equivalent |
| Index size / postings | 840 KiB, 62681 postings, 621 terms | n/a (in-memory BM25Okapi) | - |
| Top-1 agreement on 20 queries | 20/20 same document | | |

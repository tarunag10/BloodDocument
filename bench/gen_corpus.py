#!/usr/bin/env python3
"""Generate a deterministic corpus of synthetic 3-page PDFs with pypdf.

Usage:
    ~/.hermes/cache/scratch/bench-venv/bin/python bench/gen_corpus.py [n_docs]
Writes bench/corpus/doc_0000.pdf ... (gitignored; regenerate on demand).
"""
from __future__ import annotations

import random
import sys
from pathlib import Path

from pypdf import PdfWriter
from pypdf.generic import (
    DictionaryObject,
    NameObject,
    DecodedStreamObject,
)

TOPICS = [
    {"name": "quantum optics", "words": ["quantum", "optics", "laser", "photon", "beam", "interference", "lens", "coherence", "spectrum", "detector"], "phrases": [("quantum", "optics"), ("laser", "beam")]},
    {"name": "distributed databases", "words": ["database", "replica", "shard", "consensus", "raft", "transaction", "snapshot", "wal", "quorum", "compaction"], "phrases": [("write", "ahead"), ("consensus", "protocol")]},
    {"name": "supply chain logistics", "words": ["supply", "chain", "logistics", "warehouse", "freight", "inventory", "carrier", "routing", "pallet", "dispatch"], "phrases": [("supply", "chain"), ("last", "mile")]},
    {"name": "inverted index search", "words": ["index", "posting", "bm25", "phrase", "ranking", "query", "token", "snippet", "highlight", "corpus"], "phrases": [("inverted", "index"), ("search", "engine")]},
    {"name": "compiler optimization", "words": ["compiler", "ssa", "register", "inlining", "loop", "vectorize", "instruction", "pipeline", "bytecode", "codegen"], "phrases": [("dead", "code"), ("register", "allocation")]},
    {"name": "marine biology", "words": ["coral", "reef", "plankton", "salinity", "tide", "kelp", "estuary", "benthic", "larval", "ocean"], "phrases": [("coral", "reef"), ("tidal", "zone")]},
    {"name": "medieval history", "words": ["medieval", "manuscript", "charter", "feudal", "monastery", "crusade", "guild", "manor", "scribe", "chronicle"], "phrases": [("middle", "ages"), ("feudal", "system")]},
    {"name": "geothermal energy", "words": ["geothermal", "reservoir", "steam", "turbine", "drilling", "brine", "heat", "well", "basalt", "thermal"], "phrases": [("heat", "pump"), ("thermal", "gradient")]},
    {"name": "graph neural networks", "words": ["graph", "neural", "message", "passing", "adjacency", "embedding", "attention", "node", "edge", "convolution"], "phrases": [("message", "passing"), ("graph", "convolution")]},
    {"name": "ceramic art", "words": ["ceramic", "glaze", "kiln", "clay", "porcelain", "wheel", "firing", "slip", "stoneware", "oxide"], "phrases": [("high", "fire"), ("raku", "firing")]},
    {"name": "glaciology", "words": ["glacier", "ice", "crevasse", "moraine", "ablation", "firn", "meltwater", "calving", "basal", "snowpack"], "phrases": [("ice", "sheet"), ("sea", "level")]},
    {"name": "accounting standards", "words": ["ledger", "accrual", "audit", "balance", "depreciation", "liability", "equity", "revenue", "invoice", "fiscal"], "phrases": [("cash", "flow"), ("balance", "sheet")]},
    {"name": "urban planning", "words": ["zoning", "transit", "density", "sidewalk", "housing", "parcel", "boulevard", "mixed", "permit", "corridor"], "phrases": [("mixed", "use"), ("public", "transit")]},
    {"name": "beekeeping", "words": ["hive", "queen", "apiary", "nectar", "pollen", "brood", "honeycomb", "smoker", "forage", "swarm"], "phrases": [("queen", "bee"), ("honey", "comb")]},
    {"name": "wireless protocols", "words": ["antenna", "channel", "fading", "modulation", "packet", "latency", "beacon", "handshake", "carrier", "spectrum"], "phrases": [("carrier", "sense"), ("frame", "aggregation")]},
    {"name": "botany", "words": ["leaf", "stomata", "xylem", "phloem", "chlorophyll", "root", "seedling", "pollen", "canopy", "transpiration"], "phrases": [("vascular", "plant"), ("root", "system")]},
    {"name": "typography", "words": ["serif", "kerning", "leading", "glyph", "typeface", "baseline", "ligature", "italic", "weight", "counter"], "phrases": [("font", "family"), ("line", "height")]},
    {"name": "ocean shipping", "words": ["container", "harbor", "berth", "draft", "ballast", "manifest", "customs", "tugboat", "anchorage", "cabotage"], "phrases": [("container", "ship"), ("port", "authority")]},
    {"name": "database recovery", "words": ["checkpoint", "undo", "redo", "log", "crash", "recovery", "durability", "buffer", "flush", "latency"], "phrases": [("crash", "recovery"), ("write", "ahead")]},
    {"name": "astronomy", "words": ["nebula", "pulsar", "quasar", "telescope", "redshift", "orbit", "exoplanet", "galaxy", "spectroscopy", "accretion"], "phrases": [("solar", "system"), ("black", "hole")]},
]

FILLER = [
    "the", "of", "and", "to", "in", "a", "is", "that", "for", "with", "as", "on", "by", "this",
    "from", "at", "are", "be", "or", "an", "we", "can", "which", "it", "not", "but", "then",
    "when", "over", "between", "through", "under", "each", "more", "most", "some", "such",
    "than", "into", "about", "after", "before", "while", "where", "also", "these", "those",
    "given", "used", "using", "often", "many", "several", "small", "large", "new", "old",
]


def para(rng: random.Random, topic: dict, n_words: int) -> str:
    words: list[str] = []
    while len(words) < n_words:
        r = rng.random()
        if r < 0.16 and topic["phrases"]:
            a, b = rng.choice(topic["phrases"])
            words.append(a)
            words.append(b)
        elif r < 0.45:
            words.append(rng.choice(topic["words"]))
        else:
            words.append(rng.choice(FILLER))
    out = " ".join(words)
    return out[0].upper() + out[1:] + "."


def make_pdf(path: Path, title: str, pages: list[list[str]]) -> None:
    w = PdfWriter()
    font = DictionaryObject({
        NameObject("/Type"): NameObject("/Font"),
        NameObject("/Subtype"): NameObject("/Type1"),
        NameObject("/BaseFont"): NameObject("/Helvetica"),
        NameObject("/Encoding"): NameObject("/WinAnsiEncoding"),
    })
    font_ref = w._add_object(font)
    for pi, lines in enumerate(pages):
        page = w.add_blank_page(width=612, height=792)
        parts = []
        if pi == 0:
            parts.append("( " + title.replace("(", "\\(").replace(")", "\\)") + ") Tj 0 -20 Td")
        for line in lines:
            parts.append("(" + line.replace("(", "\\(").replace(")", "\\)") + ") Tj 0 -14 Td")
        content = "BT /F1 11 Tf 72 742 Td " + " ".join(parts) + " ET"
        cs = DecodedStreamObject()
        cs.set_data(content.encode("latin-1"))
        cs = cs.flate_encode()
        cs_ref = w._add_object(cs)
        page[NameObject("/Contents")] = cs_ref
        page[NameObject("/Resources")] = DictionaryObject({
            NameObject("/Font"): DictionaryObject({NameObject("/F1"): font_ref})
        })
    with open(path, "wb") as f:
        w.write(f)


def main() -> None:
    n_docs = int(sys.argv[1]) if len(sys.argv) > 1 else 300
    out_dir = Path(__file__).resolve().parent / "corpus"
    out_dir.mkdir(parents=True, exist_ok=True)
    for old in out_dir.glob("*.pdf"):
        old.unlink()
    rng = random.Random(4242)
    total_bytes = 0
    for i in range(n_docs):
        topic = TOPICS[i % len(TOPICS)]
        title = f"Document {i:04d}: {topic['name']}"
        pages = []
        for _ in range(3):
            # 2 paragraphs, 3 wrapped lines each, ~11 words per line
            lines = []
            for _p in range(2):
                text = para(rng, topic, 34)
                words = text.split()
                for k in range(0, len(words), 11):
                    lines.append(" ".join(words[k:k + 11]))
            pages.append(lines)
        path = out_dir / f"doc_{i:04d}.pdf"
        make_pdf(path, title, pages)
        total_bytes += path.stat().st_size
    print(f"generated {n_docs} PDFs ({total_bytes / 1024:.1f} KiB) in {out_dir}")


if __name__ == "__main__":
    main()

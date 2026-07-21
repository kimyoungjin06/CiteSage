#!/usr/bin/env python3
"""Build (or incrementally extend) the full-text chunk index from PDFs.

Chunking = the PROVEN sliding window (1000 chars / 200 overlap; fulltext eval
0.10 -> 1.10), plus an IMRaD SECTION TAG on each chunk. Section headers are
detectable in ~65% of our PDFs (measured); tagging degrades gracefully to
"body" elsewhere — unlike hard section-boundary chunking, it can't hurt the
retrieval geometry that already works.

Modes:
  uv run python scisci/build_chunk_index.py                 # full build
  uv run python scisci/build_chunk_index.py --incremental   # only NEW pdfs:
        extract + tag + embed, APPEND to chunk_emb.npy / chunk_meta.jsonl
  uv run python scisci/build_chunk_index.py --retag         # one-time: add
        section tags to existing untagged chunks (metadata only, no re-embed)

Outputs under data/index/chunks/:
- chunk_emb.npy      (N, 1024) float32
- chunk_meta.jsonl   {chunk_id, work_id, section, text}
"""

import argparse
import json
import re
import sys
from pathlib import Path

from scisci_config import EMBED_MODEL  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
CORPUS = ROOT / "data" / "corpus" / "openalex_scisci.jsonl"
PDF_DIR = ROOT / "data" / "pdfs"
OUTDIR = ROOT / "data" / "index" / "chunks"
META = OUTDIR / "chunk_meta.jsonl"
EMB = OUTDIR / "chunk_emb.npy"

CHUNK_CHARS = 1000
OVERLAP = 200
MIN_CHUNK = 300

REF_HEAD = re.compile(r"\n\s*(references|bibliography|literature cited)\s*\n", re.I)
WS = re.compile(r"[ \t]+")
MULTINL = re.compile(r"\n{2,}")

# IMRaD-family section headers (numbered/unnumbered variants; ~65% coverage measured)
SECTION_PATTERNS = [
    ("methods", re.compile(r"(?:^|\W)(?:\d+\.?\s*)?(?:METHODS?|Methods?|METHODOLOGY|"
                           r"Methodology|Materials and [Mm]ethods|Data and [Mm]ethods)\b")),
    ("results", re.compile(r"(?:^|\W)(?:\d+\.?\s*)?(?:RESULTS?|Results?|FINDINGS|Findings)\b")),
    ("discussion", re.compile(r"(?:^|\W)(?:\d+\.?\s*)?(?:DISCUSSION|Discussion)\b")),
    ("conclusion", re.compile(r"(?:^|\W)(?:\d+\.?\s*)?(?:CONCLUSIONS?|Conclusions?|"
                              r"Concluding remarks)\b")),
    ("intro", re.compile(r"(?:^|\W)(?:\d+\.?\s*)?(?:INTRODUCTION|Introduction)\b")),
    ("background", re.compile(r"(?:^|\W)(?:\d+\.?\s*)?(?:LITERATURE REVIEW|"
                              r"Literature [Rr]eview|Related [Ww]ork|BACKGROUND|Background)\b")),
]


def extract_body(path):
    from pypdf import PdfReader
    try:
        reader = PdfReader(str(path))
        pages = [p.extract_text() or "" for p in reader.pages]
    except Exception:
        return None
    if not pages:
        return None
    body = "\n".join(pages[1:] if len(pages) > 2 else pages)
    m = REF_HEAD.search(body)
    if m:
        body = body[:m.start()]
    body = WS.sub(" ", body)
    body = MULTINL.sub("\n", body)
    return body.strip()


def section_marks(text):
    """Sorted (offset, section) header positions in the body text."""
    marks = []
    for name, pat in SECTION_PATTERNS:
        for m in pat.finditer(text):
            marks.append((m.start(), name))
    return sorted(marks)


def section_at(marks, offset):
    cur = "body"
    for pos, name in marks:
        if pos <= offset:
            cur = name
        else:
            break
    return cur


def chunk_rows(wid, body):
    """Yield chunk dicts with offset-accurate section tags."""
    marks = section_marks(body)
    i = j = 0
    while i < len(body):
        seg = body[i:i + CHUNK_CHARS]
        if len(seg) >= MIN_CHUNK and sum(c.isalpha() for c in seg) >= 0.5 * len(seg):
            yield {"chunk_id": f"{wid}#{j}", "work_id": wid,
                   "section": section_at(marks, i), "text": seg.strip()}
            j += 1
        i += CHUNK_CHARS - OVERLAP


def embed(texts):
    from sentence_transformers import SentenceTransformer
    model = SentenceTransformer(EMBED_MODEL)
    model.max_seq_length = 512
    return model.encode(texts, batch_size=16, normalize_embeddings=True,
                        show_progress_bar=True).astype("float32")


def full_build(corpus_ids):
    import numpy as np
    rows = []
    n_pdf = 0
    for wid in corpus_ids:
        path = PDF_DIR / f"{wid}.pdf"
        if not path.exists():
            continue
        body = extract_body(path)
        if not body or len(body) < MIN_CHUNK:
            continue
        n_pdf += 1
        rows.extend(chunk_rows(wid, body))
        if n_pdf % 200 == 0:
            print(f"  extracted {n_pdf} pdfs, {len(rows)} chunks", file=sys.stderr)
    with META.open("w") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    np.save(EMB, embed([r["text"] for r in rows]))
    print(f"full build: {n_pdf} pdfs -> {len(rows)} chunks")


def incremental(corpus_ids):
    """Extract/tag/embed only PDFs not yet in the chunk index; append."""
    import numpy as np
    have = set()
    if META.exists():
        for line in META.open():
            have.add(json.loads(line)["work_id"])
    new_ids = [w for w in corpus_ids
               if w not in have and (PDF_DIR / f"{w}.pdf").exists()]
    if not new_ids:
        print("incremental: no new PDFs — chunk index up to date")
        return
    rows = []
    for wid in new_ids:
        body = extract_body(PDF_DIR / f"{wid}.pdf")
        if body and len(body) >= MIN_CHUNK:
            rows.extend(chunk_rows(wid, body))
    if not rows:
        print(f"incremental: {len(new_ids)} new PDFs but no usable chunks")
        return
    new_emb = embed([r["text"] for r in rows])
    old_emb = np.load(EMB)
    np.save(EMB, np.concatenate([old_emb, new_emb]))
    with META.open("a") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(f"incremental: +{len(new_ids)} pdfs, +{len(rows)} chunks "
          f"(total {old_emb.shape[0] + len(rows)})")


def retag():
    """Add section tags to existing untagged chunks — metadata only.

    Offsets aren't stored, but chunk_id carries the ordinal j and the stride is
    fixed, so offset ~= j * (CHUNK_CHARS - OVERLAP). Header detection runs on
    each chunk's own text and propagates forward within a work.
    """
    rows = [json.loads(line) for line in META.open()]
    by_work = {}
    for r in rows:
        by_work.setdefault(r["work_id"], []).append(r)
    n_tagged = 0
    for wid, rs in by_work.items():
        rs.sort(key=lambda r: int(r["chunk_id"].split("#")[1]))
        cur = "body"
        for r in rs:
            marks = section_marks(r["text"])
            if marks:
                cur = marks[-1][1]        # last header in this chunk wins forward
                first = marks[0]
                if r.get("section") in (None, "body"):
                    r["section"] = section_at([first], len(r["text"])) \
                        if first[0] > len(r["text"]) * 0.5 else first[1]
            if "section" not in r or r["section"] is None:
                r["section"] = cur
            n_tagged += 1
    with META.open("w") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    from collections import Counter
    dist = Counter(r["section"] for r in rows)
    print(f"retag: {n_tagged} chunks, section dist: {dict(dist.most_common())}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--incremental", action="store_true")
    ap.add_argument("--retag", action="store_true")
    args = ap.parse_args()
    OUTDIR.mkdir(parents=True, exist_ok=True)
    corpus_ids = [json.loads(l)["id"] for l in CORPUS.open()]
    if args.retag:
        retag()
    elif args.incremental:
        incremental(corpus_ids)
    else:
        full_build(corpus_ids)


if __name__ == "__main__":
    main()

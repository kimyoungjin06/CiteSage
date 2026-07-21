#!/usr/bin/env python3
"""Code-based extraction of the citation PARAGRAPH (window), from our own PDFs.

For a citing paper A (with a PDF) and a cited paper B (in corpus), locate where
A mentions B and return the surrounding sentence-window (~a paragraph), which is
the argumentative unit needed for dispute detection (one sentence isn't enough).

Matching = author-year (first-author surname + pub year, incl. "et al."). Numeric
citation styles ([12]) are NOT resolved here — that needs reference-list parsing
(GROBID); this measures how far pure-Python author-year matching gets us.

Run as a coverage probe:
  uv run python cite_paragraph.py            # coverage over sampled citation edges
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CORPUS = ROOT / "data" / "corpus" / "openalex_scisci.jsonl"
PDF_DIR = ROOT / "data" / "pdfs"
WINDOW = 2   # sentences on each side of the citation sentence

_SENT = re.compile(r"(?<=[.!?])\s+(?=[A-Z(])")
_WS = re.compile(r"[ \t ]+")


def pdf_text(wid):
    from pypdf import PdfReader
    p = PDF_DIR / f"{wid}.pdf"
    if not p.exists():
        return None
    try:
        reader = PdfReader(str(p))
        txt = "\n".join(pg.extract_text() or "" for pg in reader.pages)
    except Exception:
        return None
    txt = txt.replace("-\n", "")            # de-hyphenate line breaks
    txt = _WS.sub(" ", txt.replace("\n", " "))
    return txt


def surname(name):
    return re.sub(r"[^A-Za-z]", "", (name or "").split()[-1]) if name else ""


def find_citation_window(text, cited, window=WINDOW):
    """Return the sentence-window around where `text` cites `cited`, or None."""
    if not text or not cited.get("authors"):
        return None
    sn = surname(cited["authors"][0])
    yr = str(cited.get("year") or "")
    if len(sn) < 3:
        return None
    sents = _SENT.split(text)
    # patterns: "Surname ... (YYYY)" or "Surname et al" near the year
    pat_year = re.compile(r"\b" + re.escape(sn) + r"\b")
    for i, s in enumerate(sents):
        if pat_year.search(s) and (yr in s or "et al" in s.lower()):
            lo, hi = max(0, i - window), min(len(sents), i + window + 1)
            return " ".join(sents[lo:hi]).strip()
    return None


def main():
    import random
    corpus = {json.loads(l)["id"]: json.loads(l) for l in CORPUS.open()}
    # citation edges where the CITING paper has a PDF
    have_pdf = {w for w in corpus if (PDF_DIR / f"{w}.pdf").exists()}
    edges = []
    for w, r in corpus.items():
        if w in have_pdf:
            for ref in r.get("referenced_works") or []:
                if ref in corpus and corpus[ref].get("authors"):
                    edges.append((w, ref))
    print(f"citation edges w/ citing-PDF: {len(edges)}", file=sys.stderr)

    random.seed(0)
    sample = random.sample(edges, min(300, len(edges)))
    text_cache = {}
    hit = 0
    examples = []
    for citing, cited in sample:
        if citing not in text_cache:
            text_cache[citing] = pdf_text(citing)
        win = find_citation_window(text_cache[citing], corpus[cited])
        if win:
            hit += 1
            if len(examples) < 4 and len(win) > 200:
                examples.append((corpus[cited]["authors"][0], corpus[cited]["year"], win))
    print(f"\npara-extraction coverage: {hit}/{len(sample)} = {hit/len(sample):.0%}")
    n_sent_avg = "n/a"
    print("\n=== 추출된 인용 문단 예시 ===")
    for auth, yr, w in examples:
        print(f"[cited: {auth} {yr}]")
        print(f"  {w[:340]}\n")


if __name__ == "__main__":
    main()

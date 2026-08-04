#!/usr/bin/env python3
"""Fetch the KRISS chemical-metrology corpus from OpenAlex (kriss-chem branch).

Seed sets (all with has_abstract:true; deduped by id, first-seen set wins):
  A. kriss           — all works from KRISS (I2799611809), tagged "seed_authors"
                       for compatibility with PDF-priority / train / eval scripts
  B. metrologia      — journal Metrologia (S7291761)
  C. acqual          — journal Accreditation and Quality Assurance (S177975795)
  D. anachem_canon   — topic T10908 (Analytical Chemistry & Chromatography),
                       year >= 2000, cited_by_count > 99
  E. uncertainty     — topic T11890 (Scientific Measurement & Uncertainty
                       Evaluation), year >= 2000, cited_by_count > 99

Output: data/corpus/openalex_scisci.jsonl (one work per line, deduped by id).
Re-running refetches every set but dedup keeps it idempotent/incremental.
"""

import json
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

from scisci_config import MAILTO  # noqa: E402
BASE = "https://api.openalex.org/works"
OUT = Path(__file__).resolve().parent.parent / "data" / "corpus" / "openalex_scisci.jsonl"

# NOTE: the KRISS set keeps the tag "seed_authors" so downstream scripts that
# special-case the seed slice (download_oa_pdfs, make_train_data, make_eval_set)
# treat institute papers as the priority set without modification.
FILTER_SETS = [
    ("seed_authors", "authorships.institutions.lineage:i2799611809,has_abstract:true"),
    ("metrologia", "primary_location.source.id:s7291761,has_abstract:true"),
    ("acqual", "primary_location.source.id:s177975795,has_abstract:true"),
    ("anachem_canon", "topics.id:T10908,cited_by_count:>99,from_publication_date:2000-01-01,has_abstract:true"),
    ("uncertainty", "topics.id:T11890,cited_by_count:>99,from_publication_date:2000-01-01,has_abstract:true"),
]

FIELDS = ",".join([
    "id", "doi", "title", "display_name", "publication_year",
    "cited_by_count", "authorships", "primary_location", "topics",
    "abstract_inverted_index", "referenced_works", "open_access", "type",
])


def reconstruct_abstract(inv):
    if not inv:
        return None
    pos = {}
    for word, idxs in inv.items():
        for i in idxs:
            pos[i] = word
    return " ".join(pos[i] for i in sorted(pos))


def fetch_all(filter_str, tag):
    cursor = "*"
    n = 0
    while cursor:
        params = {
            "filter": filter_str,
            "per-page": "200",
            "cursor": cursor,
            "select": FIELDS,
            "mailto": MAILTO,
        }
        url = f"{BASE}?{urllib.parse.urlencode(params)}"
        for attempt in range(5):
            try:
                with urllib.request.urlopen(url, timeout=60) as r:
                    data = json.load(r)
                break
            except Exception as e:
                if attempt == 4:
                    raise
                print(f"  retry {attempt + 1} ({e})", file=sys.stderr)
                time.sleep(2 ** attempt)
        for w in data["results"]:
            yield w
            n += 1
        cursor = data["meta"].get("next_cursor")
        print(f"[{tag}] {n}/{data['meta']['count']}", file=sys.stderr)
        time.sleep(0.15)


def slim(w):
    loc = w.get("primary_location") or {}
    src = loc.get("source") or {}
    return {
        "id": w["id"].rsplit("/", 1)[-1],
        "doi": w.get("doi"),
        "title": w.get("display_name"),
        "year": w.get("publication_year"),
        "cited_by_count": w.get("cited_by_count"),
        "type": w.get("type"),
        "venue": src.get("display_name"),
        "authors": [
            a["author"].get("display_name")
            for a in (w.get("authorships") or [])
            if a.get("author")
        ],
        "author_ids": [
            (a["author"].get("id") or "").rsplit("/", 1)[-1]
            for a in (w.get("authorships") or [])
            if a.get("author") and a["author"].get("id")
        ],
        "topics": [t["display_name"] for t in (w.get("topics") or [])[:3]],
        "abstract": reconstruct_abstract(w.get("abstract_inverted_index")),
        "referenced_works": [r.rsplit("/", 1)[-1] for r in (w.get("referenced_works") or [])],
        "is_oa": (w.get("open_access") or {}).get("is_oa"),
        "oa_url": (w.get("open_access") or {}).get("oa_url"),
    }


def main():
    OUT.parent.mkdir(parents=True, exist_ok=True)
    seen = set()
    rows = []

    if OUT.exists():
        with OUT.open() as f:
            for line in f:
                r = json.loads(line)
                seen.add(r["id"])
                rows.append(r)
        print(f"loaded existing corpus: {len(rows)}", file=sys.stderr)

    for tag, filt in FILTER_SETS:
        for w in fetch_all(filt, tag):
            wid = w["id"].rsplit("/", 1)[-1]
            if wid not in seen:
                seen.add(wid)
                r = slim(w)
                r["source_set"] = tag
                rows.append(r)

    with OUT.open("w") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    n_abs = sum(1 for r in rows if r["abstract"])
    n_oa = sum(1 for r in rows if r["is_oa"])
    print(f"total={len(rows)} with_abstract={n_abs} open_access={n_oa} -> {OUT}")


if __name__ == "__main__":
    main()

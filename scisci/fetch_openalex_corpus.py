#!/usr/bin/env python3
"""Fetch the SciSci seed corpus from OpenAlex.

Part A: all works by seed authors (Dashun Wang, James A. Evans).
Part B: topic T10102 (scientometrics), year >= 2000, cited_by_count >= 50.

Output: data/corpus/openalex_scisci.jsonl (one work per line, deduped by id).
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

SEED_AUTHORS = ["A5002041772", "A5076633756", "A5043251311"]  # Dashun Wang, James A. Evans x2
TOPIC_FILTER = "topics.id:T10102,cited_by_count:>49,from_publication_date:2000-01-01"

# Recent papers get relaxed citation thresholds (they had less time to accrue citations).
RECENT_FILTERS = [
    ("topic_recent_2022_23", "topics.id:T10102,cited_by_count:>9,from_publication_date:2022-01-01,to_publication_date:2023-12-31"),
    ("topic_recent_2024", "topics.id:T10102,cited_by_count:>4,from_publication_date:2024-01-01,to_publication_date:2024-12-31"),
    ("topic_recent_2025_26", "topics.id:T10102,cited_by_count:>1,from_publication_date:2025-01-01"),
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
                seen.add("https://openalex.org/" + r["id"])
                rows.append(r)
        print(f"loaded existing corpus: {len(rows)}", file=sys.stderr)
    else:
        author_filter = "author.id:" + "|".join(SEED_AUTHORS)
        for w in fetch_all(author_filter, "seed-authors"):
            wid = w["id"]
            if wid not in seen:
                seen.add(wid)
                r = slim(w)
                r["source_set"] = "seed_authors"
                rows.append(r)

        for w in fetch_all(TOPIC_FILTER, "topic-t10102"):
            wid = w["id"]
            if wid not in seen:
                seen.add(wid)
                r = slim(w)
                r["source_set"] = "topic_t10102"
                rows.append(r)

    for tag, filt in RECENT_FILTERS:
        for w in fetch_all(filt, tag):
            wid = w["id"]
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

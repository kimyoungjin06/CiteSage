#!/usr/bin/env python3
"""Download open-access PDFs for the corpus, best-effort and resumable.

Priority: seed-author papers first, then by citation count descending.
Only saves responses that are actually PDFs (content sniff), skips existing.
Progress/failures logged to data/pdfs/download_log.tsv.
"""

import json
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CORPUS = ROOT / "data" / "corpus" / "openalex_scisci.jsonl"
PDF_DIR = ROOT / "data" / "pdfs"
LOG = PDF_DIR / "download_log.tsv"

from scisci_config import MAILTO  # noqa: E402
UA = f"scisci-assistant/0.1 (mailto:{MAILTO})"


def load_targets():
    rows = []
    with CORPUS.open() as f:
        for line in f:
            r = json.loads(line)
            if r.get("is_oa") and r.get("oa_url"):
                rows.append(r)
    rows.sort(key=lambda r: (r["source_set"] != "seed_authors", -(r.get("cited_by_count") or 0)))
    return rows


def fetch_pdf(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/pdf,*/*"})
    with urllib.request.urlopen(req, timeout=45) as resp:
        head = resp.read(5)
        if not head.startswith(b"%PDF"):
            return None
        return head + resp.read()


def main():
    PDF_DIR.mkdir(parents=True, exist_ok=True)
    done = set()
    if LOG.exists():
        with LOG.open() as f:
            done = {line.split("\t", 1)[0] for line in f}

    targets = load_targets()
    print(f"targets={len(targets)} already_attempted={len(done)}", file=sys.stderr)

    with LOG.open("a") as logf:
        for i, r in enumerate(targets):
            wid = r["id"]
            out = PDF_DIR / f"{wid}.pdf"
            if wid in done or out.exists():
                continue
            status = "fail"
            try:
                data = fetch_pdf(r["oa_url"])
                if data:
                    out.write_bytes(data)
                    status = f"ok:{len(data)}"
                else:
                    status = "not_pdf"
            except Exception as e:
                status = f"error:{type(e).__name__}"
            logf.write(f"{wid}\t{status}\t{r['oa_url']}\n")
            logf.flush()
            if i % 50 == 0:
                n_ok = len(list(PDF_DIR.glob("W*.pdf")))
                print(f"[{i}/{len(targets)}] pdfs_on_disk={n_ok}", file=sys.stderr)
            time.sleep(1.0)

    n_ok = len(list(PDF_DIR.glob("W*.pdf")))
    print(f"finished: pdfs_on_disk={n_ok}")


if __name__ == "__main__":
    main()

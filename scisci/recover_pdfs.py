#!/usr/bin/env python3
"""Recover PDFs that the first download pass missed.

Routes, tried in order per work:
1. alternative pdf_url candidates from OpenAlex locations (incl. PMC/arXiv)
2. the original oa_url again, with a browser User-Agent
3. citation_pdf_url meta tag scraped from the landing page

Appends to data/pdfs/recover_log.tsv; resumable.
"""

import json
import re
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CORPUS = ROOT / "data" / "corpus" / "openalex_scisci.jsonl"
PDF_DIR = ROOT / "data" / "pdfs"
FIRST_LOG = PDF_DIR / "download_log.tsv"
LOG = PDF_DIR / "recover_log.tsv"

from scisci_config import MAILTO  # noqa: E402
BROWSER_UA = ("Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
              "(KHTML, like Gecko) Chrome/126.0 Safari/537.36")

META_RE = re.compile(
    rb'<meta[^>]+name=["\']citation_pdf_url["\'][^>]+content=["\']([^"\']+)["\']|'
    rb'<meta[^>]+content=["\']([^"\']+)["\'][^>]+name=["\']citation_pdf_url["\']',
    re.I,
)


def http_get(url, accept="application/pdf,text/html,*/*", max_bytes=None):
    req = urllib.request.Request(url, headers={
        "User-Agent": BROWSER_UA, "Accept": accept,
        "Accept-Language": "en-US,en;q=0.9",
    })
    with urllib.request.urlopen(req, timeout=45) as resp:
        return resp.read(max_bytes) if max_bytes else resp.read(), resp.geturl()


def failed_work_ids():
    ok = set()
    failed = {}
    with FIRST_LOG.open() as f:
        for line in f:
            parts = line.rstrip("\n").split("\t")
            if len(parts) < 3:
                continue
            wid, status, url = parts[0], parts[1], parts[2]
            if status.startswith("ok"):
                ok.add(wid)
            else:
                failed[wid] = url
    for wid in ok:
        failed.pop(wid, None)
    if LOG.exists():
        with LOG.open() as f:
            for line in f:
                wid = line.split("\t", 1)[0]
                failed.pop(wid, None)
    return failed


def fetch_candidates(wids):
    """Batch-query OpenAlex for all pdf_url candidates of the given works."""
    cands = {}
    wl = list(wids)
    for i in range(0, len(wl), 50):
        batch = wl[i:i + 50]
        params = {
            "filter": "ids.openalex:" + "|".join(batch),
            "per-page": "50",
            "select": "id,ids,best_oa_location,locations",
            "mailto": MAILTO,
        }
        url = f"https://api.openalex.org/works?{urllib.parse.urlencode(params)}"
        try:
            data, _ = http_get(url, accept="application/json")
            results = json.loads(data)["results"]
        except Exception as e:
            print(f"  candidate batch {i} failed: {e}", file=sys.stderr)
            continue
        for w in results:
            wid = w["id"].rsplit("/", 1)[-1]
            urls = []
            locs = [w.get("best_oa_location") or {}] + (w.get("locations") or [])
            for loc in locs:
                pu = loc.get("pdf_url")
                if pu:
                    urls.append(pu)
            pmcid = (w.get("ids") or {}).get("pmcid")
            if pmcid:
                pmc = pmcid.rsplit("/", 1)[-1]
                urls.append(f"https://pmc.ncbi.nlm.nih.gov/articles/{pmc}/pdf/")
            # keep order, drop dups
            seen = set()
            cands[wid] = [u for u in urls if not (u in seen or seen.add(u))]
        print(f"  candidates: {min(i + 50, len(wl))}/{len(wl)}", file=sys.stderr)
        time.sleep(0.15)
    return cands


def try_pdf(url):
    data, _ = http_get(url)
    if data.startswith(b"%PDF"):
        return data
    return None


def scrape_citation_pdf(landing_url):
    html, final_url = http_get(landing_url, accept="text/html,*/*", max_bytes=400_000)
    m = META_RE.search(html)
    if not m:
        return None
    pdf_url = (m.group(1) or m.group(2)).decode("utf-8", "ignore")
    pdf_url = urllib.parse.urljoin(final_url, pdf_url)
    return try_pdf(pdf_url)


def main():
    failed = failed_work_ids()
    print(f"failed works to recover: {len(failed)}", file=sys.stderr)
    cands = fetch_candidates(failed.keys())

    n_ok = 0
    with LOG.open("a") as logf:
        for i, (wid, orig_url) in enumerate(failed.items()):
            out = PDF_DIR / f"{wid}.pdf"
            if out.exists():
                continue
            data, route = None, "none"
            attempts = [(u, f"alt{j}") for j, u in enumerate(cands.get(wid, []))]
            attempts.append((orig_url, "orig_browser_ua"))
            for url, tag in attempts:
                try:
                    data = try_pdf(url)
                    if data:
                        route = tag
                        break
                except Exception:
                    pass
                time.sleep(0.3)
            if not data:
                try:
                    data = scrape_citation_pdf(orig_url)
                    if data:
                        route = "citation_meta"
                except Exception:
                    pass
            if data:
                out.write_bytes(data)
                n_ok += 1
                logf.write(f"{wid}\tok:{len(data)}\t{route}\n")
            else:
                logf.write(f"{wid}\tfail\t{route}\n")
            logf.flush()
            if i % 50 == 0:
                print(f"[{i}/{len(failed)}] recovered={n_ok}", file=sys.stderr)
            time.sleep(0.7)

    total = len(list(PDF_DIR.glob("W*.pdf")))
    print(f"recovered={n_ok} total_pdfs={total}")


if __name__ == "__main__":
    main()

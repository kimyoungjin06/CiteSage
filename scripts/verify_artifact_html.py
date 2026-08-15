#!/usr/bin/env python3
"""Verify the complete KRISS static artifact bundle and typography contract."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from scisci.artifact_html import (  # noqa: E402
    DEFAULT_STYLESHEET,
    PUBLIC_ARTIFACTS,
    ArtifactContractError,
    validate_artifact_html,
    validate_typography_assets,
)


def main() -> int:
    failures: list[str] = []
    try:
        validate_typography_assets(ROOT)
    except ArtifactContractError as error:
        failures.append(str(error))

    for name in PUBLIC_ARTIFACTS:
        path = ROOT / "artifacts" / name
        if not path.is_file():
            failures.append(f"missing artifact: {path.relative_to(ROOT)}")
            continue
        try:
            text = path.read_text(encoding="utf-8")
            validate_artifact_html(text, stylesheet_href=DEFAULT_STYLESHEET)
            if name == "cluster_map.html":
                if "document.fonts.ready" not in text or "delete c._lw" not in text:
                    failures.append(
                        "cluster_map.html does not recalculate label widths after font loading"
                    )
        except (ArtifactContractError, UnicodeDecodeError) as error:
            failures.append(f"{path.relative_to(ROOT)}: {error}")

    index = ROOT / "index.html"
    if not index.is_file():
        failures.append("missing integrated entry page: index.html")
    else:
        index_text = index.read_text(encoding="utf-8")
        for name in PUBLIC_ARTIFACTS:
            if f"artifacts/{name}" not in index_text:
                failures.append(f"index.html does not route to artifacts/{name}")
        if "docs/KRISS_METHOD_AND_MONITORING.md" not in index_text:
            failures.append("index.html does not route to the methodology document")
        if "\ufffd" in index_text:
            failures.append("index.html contains Unicode replacement characters")

    if failures:
        print("ARTIFACT_HTML_CONTRACT=FAIL")
        for failure in failures:
            print(f"- {failure}")
        return 1

    print(f"ARTIFACT_HTML_CONTRACT=PASS artifacts={len(PUBLIC_ARTIFACTS)} font=local")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

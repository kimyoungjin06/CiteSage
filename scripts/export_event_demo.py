#!/usr/bin/env python3
"""Export the canonical integrated preview into a public event repository.

The exported bundle keeps one real copy under ``demo/artifacts``. Historical
``demo/*.html`` deep links become tiny redirects so the public repository can no
longer drift into a second independently edited visualization set.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from scisci.artifact_html import (  # noqa: E402
    CONTRACT_VERSION,
    DEFAULT_STYLESHEET,
    FONT_FILE,
    FONT_LICENSE,
    PUBLIC_ARTIFACTS,
    validate_artifact_html,
    validate_typography_assets,
)


def redirect_document(name: str) -> bytes:
    target = f"artifacts/{name}"
    return f"""<!doctype html>
<html lang="ko">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta http-equiv="refresh" content="0; url={target}">
  <title>CiteSage 통합 화면으로 이동</title>
</head>
<body>
  <p><a href="{target}">CiteSage 통합 화면에서 계속 보기</a></p>
  <script>location.replace("{target}" + location.search + location.hash);</script>
</body>
</html>
""".encode("utf-8")


def canonical_bundle() -> dict[Path, bytes]:
    validate_typography_assets(ROOT)
    bundle: dict[Path, bytes] = {
        Path("index.html"): (ROOT / "index.html").read_bytes(),
        Path("assets/citesage-base.css"): (ROOT / "assets/citesage-base.css").read_bytes(),
        FONT_FILE: (ROOT / FONT_FILE).read_bytes(),
        FONT_LICENSE: (ROOT / FONT_LICENSE).read_bytes(),
        Path("docs/KRISS_METHOD_AND_MONITORING.md"): (
            ROOT / "docs/KRISS_METHOD_AND_MONITORING.md"
        ).read_bytes(),
    }
    for name in PUBLIC_ARTIFACTS:
        source = ROOT / "artifacts" / name
        text = source.read_text(encoding="utf-8")
        validate_artifact_html(text, stylesheet_href=DEFAULT_STYLESHEET)
        bundle[Path("artifacts") / name] = text.encode("utf-8")
        bundle[Path(name)] = redirect_document(name)

    manifest_files = {
        str(path): hashlib.sha256(content).hexdigest()
        for path, content in sorted(bundle.items(), key=lambda item: str(item[0]))
    }
    manifest = {
        "contract": CONTRACT_VERSION,
        "canonical_source": "CiteSage kriss-chem integrated bundle",
        "files": manifest_files,
    }
    bundle[Path("bundle-manifest.json")] = (
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n"
    ).encode("utf-8")
    return bundle


def atomic_write(path: Path, content: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_bytes(content)
    temporary.replace(path)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--destination", required=True, type=Path, help="public repository demo/")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--check", action="store_true")
    mode.add_argument("--write", action="store_true")
    args = parser.parse_args()

    destination = args.destination.resolve()
    if destination.name != "demo" or not (destination.parent / ".git").exists():
        parser.error("destination must be the demo/ directory inside a Git checkout")

    bundle = canonical_bundle()
    drift = []
    for relative, content in bundle.items():
        target = destination / relative
        if not target.is_file() or target.read_bytes() != content:
            drift.append(relative)

    if args.check:
        if drift:
            print("EVENT_DEMO_SYNC=FAIL")
            for relative in drift:
                print(f"- {relative}")
            return 1
        print(f"EVENT_DEMO_SYNC=PASS files={len(bundle)}")
        return 0

    for relative, content in bundle.items():
        atomic_write(destination / relative, content)
    print(f"EVENT_DEMO_SYNC=WRITE files={len(bundle)} redirects={len(PUBLIC_ARTIFACTS)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

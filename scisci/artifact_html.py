"""Shared document contract for static CiteSage visualization artifacts.

Artifact builders provide the page-specific ``<title>``, ``<style>``, body, and
scripts as a fragment.  This module owns the document shell and validates it
before writing so a rebuild cannot silently drop Korean encoding or typography.
"""

from __future__ import annotations

from pathlib import Path


CONTRACT_VERSION = "citesage-artifact-v1"
DEFAULT_STYLESHEET = "../assets/citesage-base.css"
FONT_FILE = Path("assets/fonts/pretendard/PretendardVariable.woff2")
FONT_LICENSE = Path("assets/fonts/pretendard/OFL.txt")
PUBLIC_ARTIFACTS = (
    "cluster_map.html",
    "demo_static.html",
    "flow_dossier.html",
    "knowledge_flow.html",
    "knowledge_sankey.html",
    "research_timeline.html",
    "theme_alluvial.html",
)


class ArtifactContractError(ValueError):
    """Raised when generated HTML does not satisfy the public artifact contract."""


def wrap_artifact_html(
    fragment: str,
    *,
    stylesheet_href: str = DEFAULT_STYLESHEET,
) -> str:
    """Wrap one artifact fragment in the canonical Korean HTML document shell."""

    fragment = fragment.lstrip("\ufeff\n\r\t ")
    if not fragment.lower().startswith("<title>"):
        raise ArtifactContractError("artifact fragment must begin with <title>")

    style_end = fragment.lower().find("</style>")
    if style_end < 0:
        raise ArtifactContractError("artifact fragment must contain a page style block")
    style_end += len("</style>")

    head_content = fragment[:style_end]
    body_content = fragment[style_end:].lstrip()
    return (
        "<!doctype html>\n"
        '<html lang="ko">\n'
        "<head>\n"
        '  <meta charset="utf-8">\n'
        '  <meta name="viewport" content="width=device-width, initial-scale=1">\n'
        '  <link rel="icon" href="data:,">\n'
        f'  <meta name="citesage-artifact-contract" content="{CONTRACT_VERSION}">\n'
        f'  <link rel="stylesheet" href="{stylesheet_href}">\n'
        f"{head_content}\n"
        "</head>\n"
        "<body>\n"
        f"{body_content.rstrip()}\n"
        "</body>\n"
        "</html>\n"
    )


def validate_artifact_html(
    document: str,
    *,
    stylesheet_href: str = DEFAULT_STYLESHEET,
) -> None:
    """Fail closed on encoding, font, or document-shell regressions."""

    lower = document.lower()
    required = {
        "doctype": "<!doctype html>",
        "Korean document language": '<html lang="ko">',
        "UTF-8 charset": '<meta charset="utf-8">',
        "mobile viewport": '<meta name="viewport"',
        "embedded empty favicon": '<link rel="icon" href="data:,">',
        "artifact contract marker": CONTRACT_VERSION,
        "shared typography stylesheet": f'href="{stylesheet_href}"',
        "head close": "</head>",
        "body open": "<body>",
        "body close": "</body>",
        "document close": "</html>",
    }
    missing = [name for name, token in required.items() if token.lower() not in lower]
    if missing:
        raise ArtifactContractError("missing artifact contract fields: " + ", ".join(missing))
    if document.count("\ufffd"):
        raise ArtifactContractError("artifact contains Unicode replacement characters")
    if lower.count("<meta charset=") != 1:
        raise ArtifactContractError("artifact must contain exactly one charset declaration")


def validate_typography_assets(root: Path) -> None:
    """Ensure a checkout or deployment contains the local font and its license."""

    missing = [path for path in (FONT_FILE, FONT_LICENSE) if not (root / path).is_file()]
    if missing:
        raise ArtifactContractError(
            "missing typography assets: " + ", ".join(str(path) for path in missing)
        )
    if (root / FONT_FILE).stat().st_size < 100_000:
        raise ArtifactContractError(f"font asset is unexpectedly small: {FONT_FILE}")
    stylesheet = (root / "assets/citesage-base.css").read_text(encoding="utf-8")
    for token in ("@font-face", 'font-family: "Pretendard"', "PretendardVariable.woff2"):
        if token not in stylesheet:
            raise ArtifactContractError(f"typography stylesheet is missing {token!r}")


def write_artifact(
    path: Path,
    fragment: str,
    *,
    stylesheet_href: str = DEFAULT_STYLESHEET,
) -> str:
    """Wrap, validate, and atomically replace a generated artifact."""

    document = wrap_artifact_html(fragment, stylesheet_href=stylesheet_href)
    validate_artifact_html(document, stylesheet_href=stylesheet_href)
    resolved = path.resolve()
    roots = [resolved.parent, *resolved.parents]
    project_root = next(
        (candidate for candidate in roots if (candidate / "assets/citesage-base.css").is_file()),
        None,
    )
    if project_root is None:
        raise ArtifactContractError(f"cannot locate project assets for {path}")
    validate_typography_assets(project_root)

    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(document, encoding="utf-8")
    temporary.replace(path)
    return document

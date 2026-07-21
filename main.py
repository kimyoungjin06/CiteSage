#!/usr/bin/env python3
"""Unified entry point for the SciSci assistant.

    python main.py doctor                 # check the environment
    python main.py ask "your question"    # one grounded, cited answer
    python main.py index                  # build corpus indexes

Anything after the command is passed through to the underlying script, so
`python main.py ask --retrieval-only "..."` works too. Configure via SCISCI_*
env vars (see .env.example) or run `python main.py doctor` first.
"""
import subprocess
import sys
from pathlib import Path

SCISCI = Path(__file__).resolve().parent / "scisci"
COMMANDS = {
    "ask": "ask.py",
    "serve": "serve.py",
    "doctor": "doctor.py",
    "index": "build_index.py",
    "chunk-index": "build_chunk_index.py",
    "fetch-corpus": "fetch_openalex_corpus.py",
    "update": "update.py",
}


def main():
    if len(sys.argv) < 2 or sys.argv[1] not in COMMANDS:
        print(__doc__)
        print("commands:", ", ".join(COMMANDS))
        sys.exit(0 if len(sys.argv) < 2 else 2)
    script = SCISCI / COMMANDS[sys.argv[1]]
    sys.exit(subprocess.call([sys.executable, str(script), *sys.argv[2:]]))


if __name__ == "__main__":
    main()

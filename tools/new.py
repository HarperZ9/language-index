#!/usr/bin/env python3
"""Start a port for a new language: python3 tools/new.py "My Language"."""

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CATALOGUE = ROOT / "evaluation/matched/catalogue"


def main():
    name = " ".join(sys.argv[1:]).strip()
    if not name:
        sys.exit('Give the language a name: make new NAME="My Language"')
    key = re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_")
    if not key or key[0].isdigit():
        key = "lang_" + key
    path = CATALOGUE / f"{key}.py"
    if path.exists():
        sys.exit(f"{path.relative_to(ROOT)} already exists. Pick another name or edit that file.")
    text = (ROOT / "tools/port_template.py").read_text()
    path.write_text(text.replace("__NAME__", name).replace("__KEY__", key))
    print(f"""Wrote {path.relative_to(ROOT)}

It is a working port that writes C, so it passes as it is:

  make try NAME={key}

Change it to {name} a piece at a time and run that again after each change.
When your compiler is ready, point at its folder:

  make try NAME={key} TOOLS=/path/to/{key}""")


if __name__ == "__main__":
    main()

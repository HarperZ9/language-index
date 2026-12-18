#!/usr/bin/env python3
"""Build one port and check every answer: python3 tools/try.py NAME [--tools DIR] [--only PROGRAM] [--extra]."""

import argparse
import hashlib
import importlib
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CATALOGUE = ROOT / "evaluation/matched/catalogue"
WORK = ROOT / ".try"


def pin(path, tool):
    """Record the toolchain's digest in a port that has none yet."""
    digest = hashlib.sha256(tool.read_bytes()).hexdigest()
    text = path.read_text()
    changed = re.sub(r'^DIGEST = ""', f'DIGEST = "{digest}"', text, count=1, flags=re.M)
    if changed != text:
        path.write_text(changed)
        print(f"Recorded the digest of {tool} in {path.relative_to(ROOT)}", flush=True)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("name", help="the port's file name in evaluation/matched/catalogue, without .py")
    cli.add_argument("--tools", default="/usr", help="folder that holds the language's toolchain")
    cli.add_argument("--only", help="check one program, by its id")
    cli.add_argument("--extra", action="store_true", help="also check the larger extra inputs")
    opt = cli.parse_args()
    key = opt.name.removesuffix(".py")
    path = CATALOGUE / f"{key}.py"
    if not path.is_file():
        sys.exit(f'No port named {key}. Start one with: make new NAME="{key}"')
    sys.path.insert(0, str(ROOT))
    sys.dont_write_bytecode = True
    module = importlib.import_module(f"evaluation.matched.catalogue.{key}")
    kit = Path(opt.tools).expanduser().resolve()
    tool = kit / module.TOOL
    if not tool.is_file():
        sys.exit(f"{tool} does not exist. TOOLS is the folder that contains {module.TOOL}.")
    pin(path, tool)
    links = WORK / "tools"
    links.mkdir(parents=True, exist_ok=True)
    link = links / module.NAME
    if link.is_symlink():
        link.unlink()
    link.symlink_to(kit, target_is_directory=True)
    args = [sys.executable, "-B", "-m", "evaluation.matched.catalogue.check", key]
    if opt.only:
        args += ["--only", opt.only]
    if opt.extra:
        args.append("--extra")
    code = subprocess.call(args, cwd=ROOT, env={**os.environ, "AGENT_TOOLS": str(links)})
    if code:
        sys.exit("\nSome programs gave a wrong answer. Each FAIL line shows the input, what came back and what was expected.")
    if not opt.only:
        print(f"\nEvery program answered correctly. Open a pull request that adds {path.relative_to(ROOT)}.")


if __name__ == "__main__":
    main()

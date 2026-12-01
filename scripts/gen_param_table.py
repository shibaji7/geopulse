#!/usr/bin/env python
"""Write the table of every shipped parameter into ``docs/user/parameters.md``.

The table sits between ``<!-- PARAMS:START -->`` and ``<!-- PARAMS:END -->`` and is
generated from ``geopulse/config/defaults/*.toml``, so the documentation cannot
drift from the code. ``--check`` only reports whether the page is up to date
(exit status 1 if not), which is what the test suite does.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from geopulse.config import default_parameters

DOC = Path(__file__).resolve().parents[1] / "docs" / "user" / "parameters.md"
START, END = "<!-- PARAMS:START -->", "<!-- PARAMS:END -->"


def render(text: str) -> str:
    """Return ``text`` with the block between the markers replaced by the current table."""
    head, rest = text.split(START, 1)
    _old, tail = rest.split(END, 1)
    return f"{head}{START}\n{default_parameters().table_md()}\n{END}{tail}"


def main(argv: list[str] | None = None) -> int:
    """Rewrite the page, or with ``--check`` verify it; return the process exit status."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true", help="do not write; exit 1 if out of date")
    args = parser.parse_args(argv)
    current = DOC.read_text(encoding="utf-8")
    updated = render(current)
    if updated == current:
        print(f"{DOC.name}: parameter table is up to date")
        return 0
    if args.check:
        print(f"{DOC.name}: parameter table is out of date; run scripts/gen_param_table.py")
        return 1
    DOC.write_text(updated, encoding="utf-8")
    print(f"{DOC.name}: parameter table rewritten")
    return 0


if __name__ == "__main__":
    sys.exit(main())

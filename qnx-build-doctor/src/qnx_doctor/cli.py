"""Command line entry point: qnx-doctor [path] [--json]"""
from __future__ import annotations

import argparse
import dataclasses
import json
import sys

from .doctor import check_project, format_report


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        prog="qnx-doctor",
        description="Static health checks for QNX 8.0 recursive-make projects "
                    "(host tool: no QNX target required).")
    ap.add_argument("path", nargs="?", default=".", help="project root (default: .)")
    ap.add_argument("--json", action="store_true", help="emit findings as JSON")
    ap.add_argument("--strict", action="store_true",
                    help="exit non-zero on warnings as well as errors")
    args = ap.parse_args(argv)

    rep = check_project(args.path)
    if args.json:
        print(json.dumps({
            "root": rep.root, "makefiles": rep.makefiles,
            "variants": sorted(rep.variants), "libs": sorted(rep.libs),
            "errors": rep.errors, "warnings": rep.warnings,
            "findings": [dataclasses.asdict(f) for f in rep.findings],
        }, indent=2))
    else:
        print(format_report(rep))
    if rep.errors or (args.strict and rep.warnings):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())

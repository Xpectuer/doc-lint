"""CLI entry point for doc_lint."""

import argparse
import os
import subprocess
import sys

from doc_lint.core import build_graph, check_coverage, get_eligible_files
from doc_lint.reporter import format_human, format_json


def _find_git_root():
    """Find git root by running git rev-parse --show-toplevel."""
    try:
        result = subprocess.run(
            ["git", "rev-parse", "--show-toplevel"],
            capture_output=True,
            text=True,
            check=True,
        )
        return result.stdout.strip()
    except subprocess.CalledProcessError:
        cwd = os.getcwd()
        if os.path.isdir(os.path.join(cwd, ".git")):
            return cwd
        return None


def main():
    """CLI entry point with argparse."""
    parser = argparse.ArgumentParser(description="Markdown doc coverage linter.")
    parser.add_argument("--strict", action="store_true", help="Exit 1 if issues exist")
    parser.add_argument("--json", action="store_true", help="Output JSON")
    parser.add_argument("--bare-paths", action="store_true", help="Include bare paths")
    parser.add_argument("--entry-point", default="CLAUDE.md", help="Entry point markdown file")
    parser.add_argument("--include-glob", action="append", help="Glob patterns to include")
    parser.add_argument("--verbose", action="store_true", help="Verbose output")
    args = parser.parse_args()

    git_root = _find_git_root()
    if git_root is None:
        print("Error: not inside a git repository", file=sys.stderr)
        return 1

    entry_point = args.entry_point
    if not os.path.isabs(entry_point):
        entry_point = os.path.join(git_root, entry_point)

    linked, dead = build_graph(entry_point, git_root, include_bare_paths=args.bare_paths)
    eligible = get_eligible_files(git_root)
    unlinked = check_coverage(git_root, linked, eligible)

    results = {
        "linked": [{"path": p, **info} for p, info in linked.items()],
        "unlinked": [{"path": p[0], "suggestion": p[1]} for p in unlinked],
        "dead": [{"path": t, "source_file": s, "source_line": l} for t, s, l in dead],
    }

    if args.json:
        print(format_json(results))
    else:
        print(format_human(results))

    if args.strict and (unlinked or dead):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())

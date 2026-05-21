# doc-lint

Markdown documentation coverage linter for `CLAUDE.md` / `AGENTS.md` entry points.

Walks the link graph from an entry point markdown file and reports:

- **Linked** files — reachable from the entry point, with depth and chain
- **Unlinked** files — eligible markdown docs not reachable from the entry point
- **Dead links** — broken markdown links pointing to non-existent files

## Installation

```bash
pip install doc-lint
# or
uv tool install doc-lint
```

## Usage

```bash
# Basic check
doc-lint

# JSON output
doc-lint --json

# Exit 1 on issues (useful for CI)
doc-lint --strict

# Custom entry point
doc-lint --entry-point AGENTS.md
```

## How it works

1. Runs `git ls-files` to discover all tracked markdown files
2. Filters to eligible docs (excludes `docs/drafts/`, `docs/procs/`, `SKILL.md`)
3. BFS from the entry point, following markdown links
4. Reports linked, unlinked, and dead link results

## Exemptions

Skip a file by adding frontmatter:

```yaml
---
claude_md_coverage: false
---
```

Suppress individual links with `<!-- doc-lint: ignore -->` on the same or previous line.

## License

MIT

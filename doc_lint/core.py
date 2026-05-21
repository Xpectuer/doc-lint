"""Core logic for markdown link extraction and resolution."""

import os
import re
import subprocess
from pathlib import Path

SUPPRESS_MARKER = '<!-- doc-lint: ignore -->'
LINK_RE = re.compile(r'\[([^\]]*)\]\(([^)]+)\)')


def extract_markdown_links(file_path, git_root):
    """Extract markdown links from a file.

    Returns list of (target_path, source_file, line_number).
    """
    results = []
    with open(file_path, 'r', encoding='utf-8') as f:
        lines = f.readlines()
    for i, line in enumerate(lines, start=1):
        prev_line = lines[i - 2] if i > 1 else None
        if is_suppressed(line, prev_line):
            continue
        for match in LINK_RE.finditer(line):
            target = match.group(2)
            if _is_external_or_anchor(target):
                continue
            results.append((target, file_path, i))
    return results


def _is_external_or_anchor(target):
    """Check if a link target is external (URL/mailto) or an anchor-only link."""
    return '://' in target or target.startswith(('mailto:', '#'))


def resolve_link(target, source_file, git_root):
    """Resolve a link target to an absolute path.

    Returns absolute path string.
    """
    target = target.split('#')[0]
    source_dir = os.path.dirname(source_file)
    return os.path.normpath(os.path.join(source_dir, target))


def is_suppressed(line, prev_line):
    """Check if a line is suppressed from link checking.

    Returns bool.
    """
    return (
        (line and SUPPRESS_MARKER in line)
        or (prev_line and SUPPRESS_MARKER in prev_line)
    )


def has_exemption(file_path):
    """Check if a file has `claude_md_coverage: false` in YAML frontmatter.

    Returns bool.
    """
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            first_line = f.readline()
            if first_line.strip() != '---':
                return False
            lines = []
            for line in f:
                if line.strip() == '---':
                    break
                lines.append(line)
    except Exception:
        return False

    for line in lines:
        line = line.strip()
        if line.startswith('claude_md_coverage:'):
            value = line.split(':', 1)[1].strip()
            return value.lower() == 'false'
    return False


def build_graph(entry_point, git_root, include_bare_paths=False):  # noqa: ARG001
    """BFS from entry_point following markdown links.

    Returns (linked_dict, dead_links_list).
    linked_dict maps path -> {'depth': int, 'chain': [paths]}.
    dead_links_list is list of (target, source_file, line).
    """
    linked = {}
    dead = []
    queue = []

    entry_point = os.path.normpath(entry_point)
    git_root = os.path.normpath(git_root)

    if os.path.isfile(entry_point):
        queue.append((entry_point, [entry_point], 0))

    while queue:
        current, chain, depth = queue.pop(0)
        links = extract_markdown_links(current, git_root)
        for target, source_file, line in links:
            resolved = resolve_link(target, source_file, git_root)
            if os.path.isfile(resolved):
                if resolved not in linked:
                    linked[resolved] = {
                        "depth": depth + 1,
                        "chain": chain + [resolved],
                    }
                    queue.append((resolved, chain + [resolved], depth + 1))
            else:
                dead.append((target, source_file, line))

    return linked, dead


def check_coverage(git_root, linked, eligible):
    """Determine which eligible files are unlinked.

    Returns list of (rel_path, suggestion).
    """
    result = []
    for path in eligible:
        if path not in linked:
            if has_exemption(path):
                continue
            rel = os.path.relpath(path, git_root)
            result.append((rel, None))
    return result


def get_eligible_files(git_root):
    """Return set of absolute paths for git-tracked eligible files.

    Run `git ls-files`, filter by eligible globs, exclude drafts/procs/SKILL.md.
    """
    try:
        output = subprocess.run(
            ["git", "ls-files", "--cached", "--exclude-standard"],
            cwd=git_root,
            capture_output=True,
            text=True,
            check=True,
        )
        files = output.stdout.splitlines()
    except Exception:
        return set()

    eligible_globs = [
        "docs/**/*.md",
        "*/ARCHITECTURE.md",
        "*/README.md",
        "*/docs/**/*.md",
    ]

    result = set()
    for f in files:
        if not f.endswith(".md"):
            continue
        if f.startswith("docs/drafts/") or f.startswith("docs/procs/"):
            continue
        if os.path.basename(f) == "SKILL.md":
            continue
        for pattern in eligible_globs:
            if _glob_match(f, pattern):
                result.add(os.path.normpath(os.path.join(git_root, f)))
                break

    return result


def run(git_root, entry_point='CLAUDE.md', include_bare_paths=False):
    """Run the full linter and return results dict.

    Returns dict with keys: linked, unlinked, dead_links
    """
    eligible = get_eligible_files(git_root)
    linked, dead_links = build_graph(
        os.path.join(git_root, entry_point), git_root, include_bare_paths
    )
    unlinked = check_coverage(git_root, linked, eligible)

    linked_results = []
    for path, info in sorted(linked.items(), key=lambda x: x[1]['depth']):
        rel = os.path.relpath(path, git_root)
        chain_rel = [os.path.relpath(p, git_root) for p in info['chain']]
        linked_results.append({
            'path': rel,
            'status': 'linked',
            'depth': info['depth'],
            'chain': chain_rel,
        })

    return {
        'linked': linked_results,
        'unlinked': [{'path': p, 'status': 'unlinked', 'depth': None,
                       'chain': [], 'suggestion': s} for p, s in unlinked],
        'dead': [{'path': t, 'status': 'dead', 'depth': None,
                   'chain': [], 'source_file': s, 'source_line': l}
                  for t, s, l in dead_links],
    }


def _glob_match(path, pattern):
    """Simple glob match for file path patterns.

    Supports ** (recursive globstar) using pathlib.PurePath.match.
    Also handles single-segment matches when ** is used.
    Returns bool.
    """
    if Path(path).match(pattern):
        return True
    # pathlib match requires ** to match at least one directory segment.
    # For patterns like "docs/**/*.md", also match "docs/*.md" directly.
    if "**" in pattern:
        alt_pattern = pattern.replace("/**/", "/")
        if Path(path).match(alt_pattern):
            return True
    return False

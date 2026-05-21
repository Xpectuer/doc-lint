"""Human-readable table and JSON output formatting for doc_lint results."""

import json


def format_human(results):
    """Format results as human-readable table.

    results has keys: linked, unlinked, dead.
    Each is a list of dicts with path, status, depth, chain,
    plus optional suggestion, source_file, source_line.
    """
    lines = []
    for category in ("linked", "unlinked", "dead"):
        for item in results.get(category, []):
            line_parts = _format_item(item, category)
            lines.append(" | ".join(line_parts))
    summary = _summarize(results)
    if summary:
        lines.append(summary)
    return "\n".join(lines)


def _format_item(item, category):
    """Build a list of display parts for a single result item."""
    status = item.get("status", category)
    path = item.get("path", "")
    parts = [status.upper(), path]

    chain = item.get("chain", [])
    if chain:
        parts.append("chain: " + " -> ".join(chain))

    for key, label in (("suggestion", "suggestion"), ("source_file", "source")):
        value = item.get(key)
        if value:
            parts.append(f"{label}: {value}")

    source_line = item.get("source_line")
    if source_line is not None:
        parts.append(f"line: {source_line}")

    return parts


def format_json(results):
    """Format results as JSON string with {'files': [...]}."""
    files = []
    for category in ("linked", "unlinked", "dead"):
        for item in results.get(category, []):
            files.append(item)
    return json.dumps({"files": files})


def _summarize(results):
    """Internal helper returning summary string like "X linked, Y unlinked, Z dead"."""
    counts = {
        "linked": len(results.get("linked", [])),
        "unlinked": len(results.get("unlinked", [])),
        "dead": len(results.get("dead", [])),
    }
    return f"{counts['linked']} linked, {counts['unlinked']} unlinked, {counts['dead']} dead"

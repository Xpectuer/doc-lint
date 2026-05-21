"""Tests for doc_lint.reporter output formatting."""

import json

import pytest

from doc_lint.reporter import format_human, format_json, _summarize


class TestFormatHuman:
    def test_empty_results(self):
        results = {"linked": [], "unlinked": [], "dead": []}
        output = format_human(results)
        assert "linked" in output.lower() or "0" in output
        assert "unlinked" in output.lower() or "0" in output
        assert "dead" in output.lower() or "0" in output

    def test_linked_output(self):
        results = {
            "linked": [
                {
                    "path": "docs/architecture.md",
                    "status": "linked",
                    "depth": 1,
                    "chain": ["CLAUDE.md"],
                }
            ],
            "unlinked": [],
            "dead": [],
        }
        output = format_human(results)
        assert "docs/architecture.md" in output
        assert "linked" in output.lower()
        assert "CLAUDE.md" in output

    def test_unlinked_suggestion(self):
        results = {
            "linked": [],
            "unlinked": [
                {
                    "path": "docs/orphan.md",
                    "status": "unlinked",
                    "depth": 0,
                    "chain": [],
                    "suggestion": "Add link from CLAUDE.md",
                }
            ],
            "dead": [],
        }
        output = format_human(results)
        assert "docs/orphan.md" in output
        assert "Add link from CLAUDE.md" in output
        assert "unlinked" in output.lower()

    def test_dead_output(self):
        results = {
            "linked": [],
            "unlinked": [],
            "dead": [
                {
                    "path": "docs/missing.md",
                    "status": "dead",
                    "depth": 1,
                    "chain": ["CLAUDE.md"],
                    "source_file": "CLAUDE.md",
                    "source_line": 42,
                }
            ],
        }
        output = format_human(results)
        assert "docs/missing.md" in output
        assert "dead" in output.lower()
        assert "CLAUDE.md" in output
        assert "42" in output

    def test_summary_shows_counts(self):
        results = {
            "linked": [
                {"path": "a.md", "status": "linked", "depth": 1, "chain": ["root"]}
            ],
            "unlinked": [
                {"path": "b.md", "status": "unlinked", "depth": 0, "chain": []}
            ],
            "dead": [
                {"path": "c.md", "status": "dead", "depth": 1, "chain": ["root"]}
            ],
        }
        output = format_human(results)
        summary = _summarize(results)
        assert "1 linked" in summary
        assert "1 unlinked" in summary
        assert "1 dead" in summary
        assert summary in output


class TestFormatJson:
    def test_json_output(self):
        results = {"linked": [], "unlinked": [], "dead": []}
        output = format_json(results)
        parsed = json.loads(output)
        assert "files" in parsed
        assert isinstance(parsed["files"], list)

    def test_json_includes_all_categories(self):
        results = {
            "linked": [
                {
                    "path": "docs/architecture.md",
                    "status": "linked",
                    "depth": 1,
                    "chain": ["CLAUDE.md"],
                }
            ],
            "unlinked": [
                {
                    "path": "docs/orphan.md",
                    "status": "unlinked",
                    "depth": 0,
                    "chain": [],
                    "suggestion": "Add link from CLAUDE.md",
                }
            ],
            "dead": [
                {
                    "path": "docs/missing.md",
                    "status": "dead",
                    "depth": 1,
                    "chain": ["CLAUDE.md"],
                    "source_file": "CLAUDE.md",
                    "source_line": 42,
                }
            ],
        }
        output = format_json(results)
        parsed = json.loads(output)
        assert len(parsed["files"]) == 3
        paths = {f["path"] for f in parsed["files"]}
        assert paths == {"docs/architecture.md", "docs/orphan.md", "docs/missing.md"}

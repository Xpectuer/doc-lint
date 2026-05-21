"""End-to-end tests for doc_lint."""

import subprocess
import sys
from pathlib import Path

import pytest

from doc_lint.core import build_graph, check_coverage, get_eligible_files

PYTHON = sys.executable
SCRIPTS_DIR = str(Path(__file__).resolve().parents[2])


def _init_git_repo(tmp_path):
    """Initialize a git repo at tmp_path and return git_root."""
    subprocess.run(["git", "init"], cwd=str(tmp_path), check=True, capture_output=True)
    subprocess.run(
        ["git", "config", "user.email", "test@test.com"],
        cwd=str(tmp_path),
        check=True,
        capture_output=True,
    )
    subprocess.run(
        ["git", "config", "user.name", "Test"],
        cwd=str(tmp_path),
        check=True,
        capture_output=True,
    )
    return tmp_path


def _git_add_commit(tmp_path, message="init"):
    """Stage all and commit."""
    subprocess.run(
        ["git", "add", "."], cwd=str(tmp_path), check=True, capture_output=True
    )
    subprocess.run(
        ["git", "commit", "-m", message],
        cwd=str(tmp_path),
        check=True,
        capture_output=True,
    )


class TestPositiveLinkedFiles:
    def test_positive_linked_files(self, tmp_path):
        """Temp git repo with CLAUDE.md linking to docs/test.md.
        Run linter. Verify linked files found at correct depths.
        """
        git_root = _init_git_repo(tmp_path)
        claude_md = tmp_path / "CLAUDE.md"
        claude_md.write_text("[test](docs/test.md)\n")
        doc = tmp_path / "docs" / "test.md"
        doc.parent.mkdir(parents=True, exist_ok=True)
        doc.write_text("# Test\n")
        _git_add_commit(tmp_path)

        linked, dead = build_graph(str(claude_md), str(git_root))
        eligible = get_eligible_files(str(git_root))
        unlinked = check_coverage(str(git_root), linked, eligible)

        assert str(doc) in linked
        assert linked[str(doc)]["depth"] == 1
        assert linked[str(doc)]["chain"] == [str(claude_md), str(doc)]
        assert dead == []
        assert unlinked == []


class TestNegativeUnlinkedFlagged:
    def test_negative_unlinked_flagged(self, tmp_path):
        """Temp git repo with CLAUDE.md and orphan docs/test2.md (not linked).
        Run linter. Verify test2.md is flagged unlinked.
        """
        git_root = _init_git_repo(tmp_path)
        claude_md = tmp_path / "CLAUDE.md"
        claude_md.write_text("# Root\n")
        orphan = tmp_path / "docs" / "test2.md"
        orphan.parent.mkdir(parents=True, exist_ok=True)
        orphan.write_text("# Orphan\n")
        _git_add_commit(tmp_path)

        linked, dead = build_graph(str(claude_md), str(git_root))
        eligible = get_eligible_files(str(git_root))
        unlinked = check_coverage(str(git_root), linked, eligible)

        assert dead == []
        assert len(unlinked) == 1
        assert unlinked[0][0] == "docs/test2.md"


class TestDeadLinkDetected:
    def test_dead_link_detected(self, tmp_path):
        """Temp git repo with CLAUDE.md linking to non-existent docs/missing.md.
        Run linter. Verify dead link detected.
        """
        git_root = _init_git_repo(tmp_path)
        claude_md = tmp_path / "CLAUDE.md"
        claude_md.write_text("[missing](docs/missing.md)\n")
        _git_add_commit(tmp_path)

        linked, dead = build_graph(str(claude_md), str(git_root))
        eligible = get_eligible_files(str(git_root))
        unlinked = check_coverage(str(git_root), linked, eligible)

        assert len(dead) == 1
        assert dead[0] == ("docs/missing.md", str(claude_md), 1)
        assert unlinked == []


class TestExemptionRespected:
    def test_exemption_respected(self, tmp_path):
        """Temp git repo with exempt file (frontmatter `claude_md_coverage: false`).
        Run linter. Verify exempt file not flagged.
        """
        git_root = _init_git_repo(tmp_path)
        claude_md = tmp_path / "CLAUDE.md"
        claude_md.write_text("# Root\n")
        exempt = tmp_path / "docs" / "exempt.md"
        exempt.parent.mkdir(parents=True, exist_ok=True)
        exempt.write_text("---\nclaude_md_coverage: false\n---\n# Exempt\n")
        _git_add_commit(tmp_path)

        linked, dead = build_graph(str(claude_md), str(git_root))
        eligible = get_eligible_files(str(git_root))
        unlinked = check_coverage(str(git_root), linked, eligible)

        assert dead == []
        assert unlinked == []
        # Ensure the exempt file was actually considered eligible
        assert str(exempt) in eligible


class TestSuppressionRespected:
    def test_suppression_respected(self, tmp_path):
        """Temp git repo with suppressed link.
        Run linter. Verify suppressed link not followed.
        """
        git_root = _init_git_repo(tmp_path)
        claude_md = tmp_path / "CLAUDE.md"
        claude_md.write_text(
            "[suppressed](docs/suppressed.md) <!-- doc-lint: ignore -->\n"
        )
        _git_add_commit(tmp_path)

        linked, dead = build_graph(str(claude_md), str(git_root))
        eligible = get_eligible_files(str(git_root))
        unlinked = check_coverage(str(git_root), linked, eligible)

        assert dead == []
        assert unlinked == []
        assert "docs/suppressed.md" not in {d[0] for d in dead}

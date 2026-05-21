"""Tests for doc_lint.core link extraction and resolution."""

import os
import tempfile

import pytest

from doc_lint.core import (
    _glob_match,
    build_graph,
    check_coverage,
    extract_markdown_links,
    get_eligible_files,
    has_exemption,
    is_suppressed,
    resolve_link,
)


class TestExtractMarkdownLinks:
    def test_simple_link(self, tmp_path):
        git_root = tmp_path
        file_path = tmp_path / "test.md"
        file_path.write_text("[link](other.md)\n")
        result = extract_markdown_links(str(file_path), str(git_root))
        assert result == [("other.md", str(file_path), 1)]

    def test_skips_urls(self, tmp_path):
        git_root = tmp_path
        file_path = tmp_path / "test.md"
        file_path.write_text("[url](https://example.com)\n")
        result = extract_markdown_links(str(file_path), str(git_root))
        assert result == []

    def test_skips_anchor_only(self, tmp_path):
        git_root = tmp_path
        file_path = tmp_path / "test.md"
        file_path.write_text("[anchor](#section)\n")
        result = extract_markdown_links(str(file_path), str(git_root))
        assert result == []

    def test_suppression_same_line(self, tmp_path):
        git_root = tmp_path
        file_path = tmp_path / "test.md"
        file_path.write_text("[link](other.md) <!-- doc-lint: ignore -->\n")
        result = extract_markdown_links(str(file_path), str(git_root))
        assert result == []

    def test_suppression_prev_line(self, tmp_path):
        git_root = tmp_path
        file_path = tmp_path / "test.md"
        file_path.write_text("<!-- doc-lint: ignore -->\n[link](other.md)\n")
        result = extract_markdown_links(str(file_path), str(git_root))
        assert result == []


class TestResolveLink:
    def test_relative_link(self, tmp_path):
        git_root = tmp_path
        source = tmp_path / "docs" / "a.md"
        source.parent.mkdir(parents=True, exist_ok=True)
        source.write_text("")
        target = tmp_path / "docs" / "b.md"
        target.write_text("")
        result = resolve_link("b.md", str(source), str(git_root))
        assert result == str(target)

    def test_strips_anchor(self, tmp_path):
        git_root = tmp_path
        source = tmp_path / "docs" / "a.md"
        source.parent.mkdir(parents=True, exist_ok=True)
        source.write_text("")
        target = tmp_path / "docs" / "b.md"
        target.write_text("")
        result = resolve_link("b.md#section", str(source), str(git_root))
        assert result == str(target)


class TestHasExemption:
    def test_exemption_true(self, tmp_path):
        file_path = tmp_path / "exempt.md"
        file_path.write_text("---\nclaude_md_coverage: false\n---\n# Exempt\n")
        assert has_exemption(str(file_path)) is True

    def test_exemption_false(self, tmp_path):
        file_path = tmp_path / "not_exempt.md"
        file_path.write_text("---\nclaude_md_coverage: true\n---\n# Not Exempt\n")
        assert has_exemption(str(file_path)) is False

    def test_no_frontmatter(self, tmp_path):
        file_path = tmp_path / "no_fm.md"
        file_path.write_text("# No Frontmatter\n")
        assert has_exemption(str(file_path)) is False


class TestGlobMatch:
    def test_docs_rules_md(self):
        assert _glob_match("docs/rules/skill-writing.md", "docs/rules/*.md") is True

    def test_arch_md(self):
        assert _glob_match("docs/architecture.md", "docs/*.md") is True

    def test_readme(self):
        assert _glob_match("README.md", "docs/*.md") is False


class TestBuildGraph:
    def test_bfs_reaches_linked_files(self, tmp_path):
        git_root = tmp_path
        entry = tmp_path / "README.md"
        entry.write_text("[a](docs/a.md)\n")
        a = tmp_path / "docs" / "a.md"
        a.parent.mkdir(parents=True, exist_ok=True)
        a.write_text("[b](b.md)\n")
        b = tmp_path / "docs" / "b.md"
        b.write_text("# B\n")
        linked, dead = build_graph(str(entry), str(git_root))
        assert str(a) in linked
        assert str(b) in linked
        assert linked[str(a)]["depth"] == 1
        assert linked[str(b)]["depth"] == 2
        assert linked[str(b)]["chain"] == [str(entry), str(a), str(b)]
        assert dead == []

    def test_cycle_detection(self, tmp_path):
        git_root = tmp_path
        entry = tmp_path / "README.md"
        entry.write_text("[a](docs/a.md)\n")
        a = tmp_path / "docs" / "a.md"
        a.parent.mkdir(parents=True, exist_ok=True)
        a.write_text("[b](b.md)\n")
        b = tmp_path / "docs" / "b.md"
        b.write_text("[a](a.md)\n")
        linked, dead = build_graph(str(entry), str(git_root))
        assert str(a) in linked
        assert str(b) in linked
        # Should not infinite loop; chain length reflects first visit
        assert len(linked[str(a)]["chain"]) <= 3
        assert len(linked[str(b)]["chain"]) <= 3

    def test_dead_link_detection(self, tmp_path):
        git_root = tmp_path
        entry = tmp_path / "README.md"
        entry.write_text("[missing](docs/missing.md)\n")
        linked, dead = build_graph(str(entry), str(git_root))
        assert linked == {}
        assert dead == [("docs/missing.md", str(entry), 1)]


class TestCheckCoverage:
    def test_unlinked_files_flagged(self, tmp_path):
        git_root = tmp_path
        entry = tmp_path / "README.md"
        entry.write_text("# Root\n")
        orphan = tmp_path / "docs" / "orphan.md"
        orphan.parent.mkdir(parents=True, exist_ok=True)
        orphan.write_text("# Orphan\n")
        linked = {str(entry): {"depth": 0, "chain": [str(entry)]}}
        eligible = {str(entry), str(orphan)}
        result = check_coverage(str(git_root), linked, eligible)
        assert len(result) == 1
        assert result[0][0] == "docs/orphan.md"

    def test_exempt_files_skipped(self, tmp_path):
        git_root = tmp_path
        entry = tmp_path / "README.md"
        entry.write_text("# Root\n")
        exempt = tmp_path / "docs" / "exempt.md"
        exempt.parent.mkdir(parents=True, exist_ok=True)
        exempt.write_text("---\nclaude_md_coverage: false\n---\n# Exempt\n")
        linked = {str(entry): {"depth": 0, "chain": [str(entry)]}}
        eligible = {str(entry), str(exempt)}
        result = check_coverage(str(git_root), linked, eligible)
        assert result == []


class TestGetEligibleFiles:
    def test_finds_git_tracked_docs(self, tmp_path):
        git_root = tmp_path
        # Initialize a git repo so git ls-files works
        import subprocess
        subprocess.run(["git", "init"], cwd=str(git_root), check=True, capture_output=True)
        subprocess.run(["git", "config", "user.email", "test@test.com"], cwd=str(git_root), check=True, capture_output=True)
        subprocess.run(["git", "config", "user.name", "Test"], cwd=str(git_root), check=True, capture_output=True)
        doc = tmp_path / "docs" / "rules" / "skill.md"
        doc.parent.mkdir(parents=True, exist_ok=True)
        doc.write_text("# Skill\n")
        subprocess.run(["git", "add", "."], cwd=str(git_root), check=True, capture_output=True)
        subprocess.run(["git", "commit", "-m", "init"], cwd=str(git_root), check=True, capture_output=True)
        result = get_eligible_files(str(git_root))
        assert str(doc) in result

    def test_excludes_drafts_and_procs(self, tmp_path):
        git_root = tmp_path
        import subprocess
        subprocess.run(["git", "init"], cwd=str(git_root), check=True, capture_output=True)
        subprocess.run(["git", "config", "user.email", "test@test.com"], cwd=str(git_root), check=True, capture_output=True)
        subprocess.run(["git", "config", "user.name", "Test"], cwd=str(git_root), check=True, capture_output=True)
        draft = tmp_path / "docs" / "drafts" / "foo" / "plan.md"
        draft.parent.mkdir(parents=True, exist_ok=True)
        draft.write_text("# Plan\n")
        proc = tmp_path / "docs" / "procs" / "bar" / "tdd.md"
        proc.parent.mkdir(parents=True, exist_ok=True)
        proc.write_text("# TDD\n")
        skill = tmp_path / "lb-dev" / "intake" / "SKILL.md"
        skill.parent.mkdir(parents=True, exist_ok=True)
        skill.write_text("# Skill\n")
        subprocess.run(["git", "add", "."], cwd=str(git_root), check=True, capture_output=True)
        subprocess.run(["git", "commit", "-m", "init"], cwd=str(git_root), check=True, capture_output=True)
        result = get_eligible_files(str(git_root))
        assert str(draft) not in result
        assert str(proc) not in result
        assert str(skill) not in result

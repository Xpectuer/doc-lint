"""Tests for doc_lint CLI behavior."""

import json
import subprocess
import sys
from pathlib import Path

import pytest


PYTHON = sys.executable
SCRIPTS_DIR = str(Path(__file__).resolve().parents[2])


class TestCli:
    def test_help(self, tmp_path):
        result = subprocess.run(
            [PYTHON, "-m", "doc_lint", "--help"],
            capture_output=True,
            text=True,
            env={**subprocess.os.environ, "PYTHONPATH": SCRIPTS_DIR},
        )
        assert result.returncode == 0
        assert "usage:" in result.stdout.lower()

    def test_strict_exit_1(self, tmp_path):
        git_root = tmp_path
        (git_root / ".git").mkdir()
        entry = git_root / "CLAUDE.md"
        entry.write_text("[link](missing.md)\n")
        result = subprocess.run(
            [PYTHON, "-m", "doc_lint", "--strict", "--entry-point", str(entry)],
            capture_output=True,
            text=True,
            cwd=str(git_root),
            env={**subprocess.os.environ, "PYTHONPATH": SCRIPTS_DIR},
        )
        assert result.returncode == 1

    def test_default_exit_0(self, tmp_path):
        git_root = tmp_path
        (git_root / ".git").mkdir()
        entry = git_root / "CLAUDE.md"
        entry.write_text("[link](missing.md)\n")
        result = subprocess.run(
            [PYTHON, "-m", "doc_lint", "--entry-point", str(entry)],
            capture_output=True,
            text=True,
            cwd=str(git_root),
            env={**subprocess.os.environ, "PYTHONPATH": SCRIPTS_DIR},
        )
        assert result.returncode == 0

    def test_json_flag(self, tmp_path):
        git_root = tmp_path
        (git_root / ".git").mkdir()
        entry = git_root / "CLAUDE.md"
        entry.write_text("[link](missing.md)\n")
        result = subprocess.run(
            [PYTHON, "-m", "doc_lint", "--json", "--entry-point", str(entry)],
            capture_output=True,
            text=True,
            cwd=str(git_root),
            env={**subprocess.os.environ, "PYTHONPATH": SCRIPTS_DIR},
        )
        assert result.returncode == 0
        parsed = json.loads(result.stdout)
        assert "files" in parsed

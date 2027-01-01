"""The published tables and the demo page must be what the stored replies give."""

import shutil
import sys
from pathlib import Path

import pytest

from abet_agent import cli

ROOT = Path(__file__).parents[1]


def test_the_published_results_come_from_the_stored_replies(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    shutil.copytree(ROOT / "experiments" / "replies", tmp_path / "replies")
    monkeypatch.chdir(ROOT)
    for command in ("evaluate", "demo"):
        monkeypatch.setattr(sys, "argv", ["abet-agent", "--run", str(tmp_path), command])
        cli.main()
    for name in ("results.md", "results.json", "demo.html"):
        assert (tmp_path / name).read_text() == (ROOT / "experiments" / name).read_text(), name

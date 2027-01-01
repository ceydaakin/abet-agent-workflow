import json
import shutil
import sys
from pathlib import Path

import pytest
from test_evaluation import perfect

from abet_agent import cli
from abet_agent.agents.model import ReplyStore
from abet_agent.agents.runner import Result, Setup
from abet_agent.config import load_config
from abet_agent.data.store import read_department
from abet_agent.domain import Answer, Task
from abet_agent.evaluation.experiment import Case, run_department
from abet_agent.evaluation.grading import Grade

CONFIG = Path(__file__).parents[1] / "configs" / "default.toml"


def run(monkeypatch: pytest.MonkeyPatch, *arguments: str, typed: str = "") -> None:
    monkeypatch.setattr(sys, "argv", ["abet-agent", "--config", str(CONFIG), *arguments])
    monkeypatch.setattr("builtins.input", lambda prompt: typed)
    cli.main()


@pytest.fixture(scope="module")
def built(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """A folder with the data and the stored replies of a stand-in model that is always right."""
    folder = tmp_path_factory.mktemp("study")
    with pytest.MonkeyPatch.context() as patch:
        patch.chdir(folder)
        run(patch, "prepare")
        _store_replies()
    return folder


@pytest.fixture
def study(built: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    folder = tmp_path / "study"
    shutil.copytree(built, folder)
    monkeypatch.chdir(folder)
    return folder


def _store_replies() -> None:
    config = load_config(CONFIG)
    for model in config.models:
        for name, seed in config.data.test.items():
            department = read_department(Path("data") / name)
            path = cli.replies_path(Path("experiments"), model, "test")
            store = ReplyStore(path, perfect(department, seed))
            run_department(department, seed, store.ask, 6)


def draft_ids(study: Path) -> list[str]:
    return sorted(path.stem for path in (study / "outbox" / "drafts").glob("*.json"))


def test_results_are_rebuilt_from_stored_replies(
    study: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    run(monkeypatch, "evaluate")
    run(monkeypatch, "demo")
    results = json.loads((study / "experiments" / "results.json").read_text())
    for model in results.values():
        assert model["bound"]["correct"] == 75
        assert model["bound_faulty"]["correct"] == 20
    assert "Every number opens its source" in (study / "experiments" / "demo.html").read_text()


def test_one_approved_draft_leaves_and_a_denied_one_does_not(
    study: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    run(monkeypatch, "draft", "test-1/lookup-0")
    first, second, *others = draft_ids(study)
    assert len(others) == 2
    run(monkeypatch, "decide", first, "--by", "course-coordinator", typed="approve")
    run(monkeypatch, "decide", second, "--by", "course-coordinator", typed="deny")
    run(monkeypatch, "release", first)
    for refused in (first, second, *others):
        with pytest.raises(SystemExit, match="refused"):
            run(monkeypatch, "release", refused)
    (released,) = (study / "outbox" / "released").iterdir()
    assert first[:12] in released.name


def test_anything_but_a_clear_decision_records_nothing(
    study: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    run(monkeypatch, "draft", "test-1/lookup-0")
    ledger = study / "outbox" / "ledger.jsonl"
    before = ledger.read_text()
    with pytest.raises(SystemExit, match="nothing was recorded"):
        run(monkeypatch, "decide", draft_ids(study)[0], "--by", "course-coordinator", typed="y")
    assert ledger.read_text() == before


def test_a_refusal_cannot_become_a_draft(study: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    with pytest.raises(SystemExit, match="no answer that could become a draft"):
        run(monkeypatch, "draft", "test-1/missing-0")


def test_a_draft_edited_on_disk_loses_its_approval(
    study: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    run(monkeypatch, "draft", "test-1/lookup-0")
    first = draft_ids(study)[0]
    run(monkeypatch, "decide", first, "--by", "course-coordinator", typed="approve")
    path = study / "outbox" / "drafts" / f"{first}.json"
    path.write_text(json.dumps({**json.loads(path.read_text()), "target": "all@example.edu"}))
    with pytest.raises(SystemExit, match="nobody approved this exact draft"):
        run(monkeypatch, "release", first)


def test_data_of_another_version_is_refused(study: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    newer = study / "newer.toml"
    newer.write_text(CONFIG.read_text().replace("v2026.2", "v2026.9"))
    monkeypatch.setattr(sys, "argv", ["abet-agent", "--config", str(newer), "evaluate"])
    with pytest.raises(SystemExit, match="holds data v2026.2"):
        cli.main()


def test_an_unchecked_answer_never_becomes_a_draft(
    study: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Only the last setup may feed a draft, even when a weaker one has an answer."""
    task = Task("test-1/lookup-0", "test-1", "lookup", "?")
    unchecked = Case(task, Setup.TOOLS, Result(Answer(True, (), "It was 96.5%.")), Grade.FALSE)
    stopped = Case(task, Setup.BOUND, Result(None, withheld=True), Grade.WITHHELD)
    monkeypatch.setattr(cli, "stored_cases", lambda config, run, model: [unchecked, stopped])
    with pytest.raises(SystemExit, match="no answer that could become a draft"):
        run(monkeypatch, "draft", "test-1/lookup-0")
    assert draft_ids(study) == []

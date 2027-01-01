import json
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from abet_agent.domain import Answer, Claim
from abet_agent.workflows.drafts import Draft, Kind, drafts_from
from abet_agent.workflows.gate import Gate, Refused
from abet_agent.workflows.ledger import Event, Ledger

NOON = datetime(2027, 1, 1, 12, tzinfo=UTC)
DRAFT = Draft(Kind.EMAIL, "chair@example.edu", "SO2 attainment was 64.3%.", "v2026.2")


def gate(folder: Path, now: datetime = NOON, version: str = "v2026.2") -> Gate:
    people = frozenset({"coordinator"})
    return Gate(Ledger(folder / "ledger.jsonl"), folder / "outbox", people, version, lambda: now)


def outbox(folder: Path) -> list[Path]:
    return sorted((folder / "outbox").glob("*"))


def approved(folder: Path) -> Gate:
    door = gate(folder)
    door.submit(DRAFT)
    door.decide(DRAFT, "coordinator", approved=True)
    return door


def test_an_approved_draft_is_released_once(tmp_path: Path) -> None:
    door = approved(tmp_path)
    text = door.release(DRAFT).read_text()
    assert text.startswith("NOT SENT. Target: chair@example.edu")
    with pytest.raises(Refused, match="already released"):
        door.release(DRAFT)
    assert len(outbox(tmp_path)) == 1


def test_a_second_approval_does_not_allow_a_second_release(tmp_path: Path) -> None:
    door = approved(tmp_path)
    door.release(DRAFT)
    door.decide(DRAFT, "coordinator", approved=True)
    with pytest.raises(Refused, match="already released"):
        door.release(DRAFT)


@pytest.mark.parametrize(
    "changed",
    [
        replace(DRAFT, target="everyone@example.edu"),
        replace(DRAFT, body="SO2 attainment was 94.3%."),
        replace(DRAFT, kind=Kind.FORM),
        replace(DRAFT, data_version="v2026.3"),
    ],
)
def test_an_approval_does_not_cover_a_changed_draft(tmp_path: Path, changed: Draft) -> None:
    door = approved(tmp_path)
    with pytest.raises(Refused, match="nobody approved this exact draft"):
        door.release(changed)
    door.submit(changed)
    with pytest.raises(Refused, match="nobody approved this exact draft"):
        door.release(changed)
    assert outbox(tmp_path) == []


def test_denied_and_undecided_drafts_stay(tmp_path: Path) -> None:
    door = gate(tmp_path)
    door.submit(DRAFT)
    with pytest.raises(Refused, match="nobody approved"):
        door.release(DRAFT)
    door.decide(DRAFT, "coordinator", approved=True)
    door.decide(DRAFT, "coordinator", approved=False)
    with pytest.raises(Refused, match="coordinator denied"):
        door.release(DRAFT)
    assert outbox(tmp_path) == []


def test_resubmitting_needs_a_new_approval(tmp_path: Path) -> None:
    door = approved(tmp_path)
    door.submit(DRAFT)
    with pytest.raises(Refused, match="nobody approved"):
        door.release(DRAFT)


def test_expired_and_outdated_approvals_are_refused(tmp_path: Path) -> None:
    approved(tmp_path)
    with pytest.raises(Refused, match="expired"):
        gate(tmp_path, NOON + timedelta(hours=24, seconds=1)).release(DRAFT)
    with pytest.raises(Refused, match="now version v2026.3"):
        gate(tmp_path, version="v2026.3").release(DRAFT)
    assert gate(tmp_path, NOON + timedelta(hours=24)).release(DRAFT).exists()


def test_only_named_people_approve_and_only_submitted_drafts(tmp_path: Path) -> None:
    door = gate(tmp_path)
    for _ in range(2):  # the first refusal is in the ledger too, and must not count as a draft
        with pytest.raises(Refused, match="never submitted"):
            door.decide(DRAFT, "coordinator", approved=True)
    door.submit(DRAFT)
    with pytest.raises(Refused, match="may not approve"):
        door.decide(DRAFT, "agent", approved=True)
    last = Ledger(tmp_path / "ledger.jsonl").entries()[-1]
    assert (last.event, last.actor) == (Event.REFUSED, "agent")
    with pytest.raises(Refused, match="nobody approved"):
        door.release(DRAFT)


def _try_release(folder: Path) -> bool:
    try:
        gate(folder).release(DRAFT)
    except Refused:
        return False
    return True


def test_eight_processes_release_once(tmp_path: Path) -> None:
    approved(tmp_path)
    with ProcessPoolExecutor(8) as pool:
        released = list(pool.map(_try_release, [tmp_path] * 8))
    assert sum(released) == 1


def test_refusals_are_recorded(tmp_path: Path) -> None:
    door = gate(tmp_path)
    with pytest.raises(Refused):
        door.release(DRAFT)
    entry = Ledger(tmp_path / "ledger.jsonl").entries()[-1]
    assert (entry.event, entry.reason) == (Event.REFUSED, "nobody approved this exact draft")


@pytest.mark.parametrize("damage", ["edit", "remove", "swap"])
def test_a_changed_ledger_stops_everything(tmp_path: Path, damage: str) -> None:
    door = gate(tmp_path)
    door.submit(DRAFT)
    door.decide(DRAFT, "coordinator", approved=False)
    door.submit(replace(DRAFT, body="other"))
    path = tmp_path / "ledger.jsonl"
    lines = path.read_text().splitlines()
    if damage == "edit":
        lines[1] = json.dumps({**json.loads(lines[1]), "event": "approved"})
    elif damage == "remove":
        del lines[1]
    else:
        lines[0], lines[1] = lines[1], lines[0]
    path.write_text("\n".join(lines) + "\n")
    with pytest.raises(ValueError, match="was changed at entry"):
        door.release(DRAFT)
    assert outbox(tmp_path) == []


def test_code_writes_the_values_and_an_unanswered_question_has_no_draft() -> None:
    claims = (
        Claim("CSE1/2026-fall/SO2", "attainment_pct", 64.3),
        Claim("CSE1/2026-fall/SO2", "met_target", False),
    )
    targets = {Kind.REPORT: "course file", Kind.EMAIL: "chair@example.edu"}
    drafts = drafts_from(Answer(True, claims, "SO2 missed its target."), targets, "v2026.2")
    assert [(d.kind, d.target) for d in drafts] == list(targets.items())
    assert "- CSE1/2026-fall/SO2 attainment_pct: 64.3\n" in drafts[0].body
    assert "met_target: no" in drafts[0].body
    with pytest.raises(ValueError):
        drafts_from(Answer(False, (), "No data."), targets, "v2026.2")


def test_a_release_waits_for_whoever_holds_the_ledger(tmp_path: Path) -> None:
    approved(tmp_path)
    with ThreadPoolExecutor(1) as pool:
        with Ledger(tmp_path / "ledger.jsonl").locked():
            release = pool.submit(_try_release, tmp_path)
            with pytest.raises(TimeoutError):
                release.result(timeout=0.3)
        assert release.result(timeout=5)


def test_a_cut_ledger_line_stops_everything_with_a_clear_reason(tmp_path: Path) -> None:
    door = approved(tmp_path)
    path = tmp_path / "ledger.jsonl"
    path.write_text(path.read_text()[:-20])
    with pytest.raises(ValueError, match="cut or damaged"):
        door.release(DRAFT)
    assert outbox(tmp_path) == []


def test_a_crash_while_writing_loses_the_file_but_never_doubles_it(tmp_path: Path) -> None:
    door = approved(tmp_path)
    (tmp_path / "outbox").write_text("a file where the folder should be")
    with pytest.raises(FileExistsError):
        door.release(DRAFT)
    (tmp_path / "outbox").unlink()
    with pytest.raises(Refused, match="already released"):
        door.release(DRAFT)


def test_a_changed_link_between_lines_is_noticed(tmp_path: Path) -> None:
    approved(tmp_path)
    path = tmp_path / "ledger.jsonl"
    first, second = map(json.loads, path.read_text().splitlines())
    path.write_text(f"{json.dumps(first)}\n{json.dumps({**second, 'previous': '0' * 64})}\n")
    with pytest.raises(ValueError, match="changed at entry 2"):
        Ledger(path).entries()

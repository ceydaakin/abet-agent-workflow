import json
from pathlib import Path

import pytest

from abet_agent.data.store import read_department, write_department
from abet_agent.data.synthetic import generate
from abet_agent.domain import Department
from abet_agent.ingestion.calculator import all_records


def rewrite(folder: Path, name: str, old: str, new: str, fix_manifest: bool) -> None:
    from hashlib import sha256

    text = (folder / name).read_text()
    assert old in text
    changed = text.replace(old, new, 1)
    (folder / name).write_text(changed)
    if fix_manifest:
        manifest = json.loads((folder / "manifest.json").read_text())
        manifest["sha256"][name] = sha256(changed.encode()).hexdigest()
        (folder / "manifest.json").write_text(json.dumps(manifest))


def test_round_trip(department: Department, tmp_path: Path) -> None:
    write_department(department, 101, tmp_path)
    assert read_department(tmp_path) == department


def test_same_seed_same_data_and_another_seed_other_data(department: Department) -> None:
    assert generate("dev-1", 101, "v2026.2", 70, 70) == department
    assert generate("dev-1", 102, "v2026.2", 70, 70) != department


def test_a_changed_file_is_refused(department: Department, tmp_path: Path) -> None:
    write_department(department, 101, tmp_path)
    rewrite(tmp_path, "scores.csv", ",S001,C1,", ",S001,C1,1", fix_manifest=False)
    with pytest.raises(ValueError, match="does not match its manifest"):
        read_department(tmp_path)


@pytest.mark.parametrize(
    ("old", "new", "message"),
    [
        (",S001,C1,", ",S001,C1,99", "outside the range"),
        (",S001,C2,", ",S001,C1,", "graded twice"),
        (",S001,C1,", ",S999,C1,", "lacks a criterion"),
    ],
)
def test_bad_scores_are_refused(
    department: Department, tmp_path: Path, old: str, new: str, message: str
) -> None:
    write_department(department, 101, tmp_path)
    rewrite(tmp_path, "scores.csv", old, new, fix_manifest=True)
    with pytest.raises(ValueError, match=message):
        read_department(tmp_path)


def test_every_department_has_one_outcome_without_a_result() -> None:
    for seed in (11, 22, 33, 44, 55, 101, 202):
        department = generate("x", seed, "1", 70, 70)
        outcomes = sum(len(section.outcomes) for section in department.sections)
        single_terms = [source for source in all_records(department) if "/change/" not in source]
        assert len(single_terms) == outcomes - 1


def test_data_and_manifest_must_name_the_same_version(
    department: Department, tmp_path: Path
) -> None:
    write_department(department, 101, tmp_path)
    rewrite(tmp_path, "department.json", "v2026.2", "v2026.3", fix_manifest=True)
    with pytest.raises(ValueError, match="different versions"):
        read_department(tmp_path)

"""Departments on disk, with a manifest that refuses files changed by hand."""

import csv
import hashlib
import io
import json
from pathlib import Path

from abet_agent.domain import Criterion, Department, Section

MANIFEST = "manifest.json"


def write_department(department: Department, seed: int, folder: Path) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    files = {"department.json": _settings(department), "scores.csv": _scores_csv(department)}
    for name, text in files.items():
        (folder / name).write_text(text)
    manifest = {
        "version": department.version,
        "synthetic": True,
        "seed": seed,
        "sha256": {name: _digest(text) for name, text in files.items()},
    }
    (folder / MANIFEST).write_text(json.dumps(manifest, indent=2) + "\n")


def read_department(folder: Path) -> Department:
    manifest = json.loads((folder / MANIFEST).read_text())
    texts = {name: (folder / name).read_text() for name in manifest["sha256"]}
    for name, text in texts.items():
        if _digest(text) != manifest["sha256"][name]:
            raise ValueError(f"{folder / name} does not match its manifest")
    raw = json.loads(texts["department.json"])
    if raw["version"] != manifest["version"]:
        raise ValueError(f"{folder}: the data and its manifest name different versions")
    rows = list(csv.DictReader(io.StringIO(texts["scores.csv"])))
    sections = tuple(_section(item, rows) for item in raw["sections"])
    return Department(raw["name"], raw["version"], raw["pass_mark"], raw["target"], sections)


def _section(raw: dict, rows: list[dict[str, str]]) -> Section:
    criteria = tuple(Criterion(**criterion) for criterion in raw["criteria"])
    limits = {c.id: c.max_points for c in criteria}
    scores: dict[str, dict[str, int | None]] = {}
    for row in rows:
        if (row["course"], row["term"]) != (raw["course"], raw["term"]):
            continue
        student = scores.setdefault(row["student"], {})
        if row["criterion"] in student:
            raise ValueError(f"graded twice: {row}")
        points = int(row["points"]) if row["points"] else None
        if points is not None and not 0 <= points <= limits[row["criterion"]]:
            raise ValueError(f"{points} points are outside the range of {row}")
        student[row["criterion"]] = points
    for student_id, graded in scores.items():
        if graded.keys() != limits.keys():
            raise ValueError(f"{student_id} in {raw['course']} {raw['term']} lacks a criterion row")
    return Section(raw["course"], raw["term"], criteria, scores, raw["note"])


def _settings(department: Department) -> str:
    sections = [
        {
            "course": s.course,
            "term": s.term,
            "criteria": [
                {"id": c.id, "max_points": c.max_points, "weights": c.weights} for c in s.criteria
            ],
            "note": s.note,
        }
        for s in department.sections
    ]
    raw = {
        "name": department.name,
        "version": department.version,
        "pass_mark": department.pass_mark,
        "target": department.target,
        "sections": sections,
    }
    return json.dumps(raw, indent=2) + "\n"


def _scores_csv(department: Department) -> str:
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(["course", "term", "student", "criterion", "points"])
    for s in department.sections:
        for student, points in s.scores.items():
            for criterion, point in points.items():
                shown = "" if point is None else point
                writer.writerow([s.course, s.term, student, criterion, shown])
    return out.getvalue()


def _digest(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()

"""Seeded synthetic departments. No real person, course or grade is behind any value."""

import random

from abet_agent.domain import Criterion, Department, Section

TERMS = ("2025-fall", "2026-fall")
SUBJECTS = ("CSE", "ELE", "MEC", "IND", "CIV", "CHE", "BME")
NOTES = (
    "Students asked for more worked examples before the midterm. The lab sheets were reordered.",
    "The project started late because of a room change. Team work was better than expected.",
    "Attendance dropped after the midterm. The final project brief will be shortened next term.",
    "The new lab assistant helped a lot. Some students struggled with written explanations.",
)


def generate(name: str, seed: int, version: str, pass_mark: int, target: int) -> Department:
    rng = random.Random(seed)
    subject = SUBJECTS[seed % len(SUBJECTS)]
    low, high = sorted(rng.sample(range(210, 480, 10), 2))
    empty = (rng.randrange(2), rng.randrange(2))
    sections = []
    for c, number in enumerate((low, high)):
        # SO2 is taught in both courses, so that courses can be compared.
        outcomes = ("SO1", "SO2", "SO3") if c == 0 else ("SO2", "SO4", "SO5")
        criteria = _criteria(rng, outcomes)
        for t, term in enumerate(TERMS):
            # Nobody was graded on the last criterion of one section, so one outcome has no result.
            ungraded = criteria[-1].id if (c, t) == empty else None
            scores = _scores(rng, criteria, ungraded)
            course = f"{subject}{number}"
            sections.append(Section(course, term, criteria, scores, rng.choice(NOTES)))
    return Department(name, version, pass_mark, target, tuple(sections))


def _criteria(rng: random.Random, outcomes: tuple[str, str, str]) -> tuple[Criterion, ...]:
    one, two, three = outcomes
    maps = ({one: 2}, {one: 3, two: 1}, {two: 2}, {two: 2}, {three: 1})
    return tuple(
        Criterion(f"C{i}", rng.choice((10, 20, 25, 40)), weights)
        for i, weights in enumerate(maps, start=1)
    )


def _scores(
    rng: random.Random, criteria: tuple[Criterion, ...], ungraded: str | None
) -> dict[str, dict[str, int | None]]:
    difficulty = {c.id: rng.uniform(0.66, 0.86) for c in criteria}
    students = {}
    for i in range(1, rng.randint(24, 36) + 1):
        ability = rng.gauss(0, 0.08)
        points: dict[str, int | None] = {}
        for c in criteria:
            share = min(1.0, max(0.0, difficulty[c.id] + ability + rng.gauss(0, 0.1)))
            missing = c.id == ungraded or rng.random() < 0.05
            points[c.id] = None if missing else round(share * c.max_points)
        students[f"S{i:03}"] = points
    return students

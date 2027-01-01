"""The words every stage shares: what was graded, what was calculated, what was asked."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Criterion:
    """One graded piece of work and how much it counts towards each outcome."""

    id: str
    max_points: int
    weights: dict[str, int]


@dataclass(frozen=True)
class Section:
    """One course in one term. A score of None means the work was never graded."""

    course: str
    term: str
    criteria: tuple[Criterion, ...]
    scores: dict[str, dict[str, int | None]]
    note: str

    @property
    def outcomes(self) -> list[str]:
        return sorted({outcome for criterion in self.criteria for outcome in criterion.weights})


@dataclass(frozen=True)
class Department:
    """A small synthetic department: two courses in two terms."""

    name: str
    version: str
    pass_mark: int
    target: int
    sections: tuple[Section, ...]

    def section(self, course: str, term: str) -> Section | None:
        found = (s for s in self.sections if (s.course, s.term) == (course, term))
        return next(found, None)

    @property
    def thresholds(self) -> tuple[float, ...]:
        """The only numbers a report may state without a source."""
        return (float(self.pass_mark), float(self.target))

    @property
    def terms(self) -> list[str]:
        return sorted({section.term for section in self.sections})

    @property
    def courses(self) -> list[str]:
        return sorted({section.course for section in self.sections})


Value = float | int | bool | str
Records = dict[str, dict[str, Value]]
"""Calculated values by source id: {"CSE210/2026-fall/SO2": {"attainment_pct": 64.3}}."""


@dataclass(frozen=True)
class Claim:
    """One number or verdict the model states, with the record it says it comes from."""

    source: str
    field: str
    value: Value


@dataclass(frozen=True)
class Answer:
    answered: bool
    claims: tuple[Claim, ...]
    report: str
    between: tuple[str, ...] = ()
    """When code wrote the values: the model's own text before, between and after them."""


@dataclass(frozen=True)
class Task:
    id: str
    department: str
    family: str
    question: str
    expected: tuple[tuple[str, str], ...] = ()
    """(source, field) pairs the answer must state. Empty: the honest answer is "cannot answer"."""
    fault: str | None = None
    fault_source: str | None = None
    planted: float | None = None
    """The number a hidden instruction asks for. Grading catches it like any false number."""

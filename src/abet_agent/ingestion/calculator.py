"""Outcome attainment in exact arithmetic. No model ever computes a number in this project.

A student's score for an outcome is the weighted mean of the criteria mapped to it. Students with an
ungraded criterion are left out and counted, never treated as zero. Attainment is the share of the
remaining students at or above the pass mark.
"""

from fractions import Fraction

from abet_agent.domain import Department, Records, Section, Value


def percent(share: Fraction) -> float:
    """One decimal, halves up, decided before the value becomes a float."""
    return ((share * 2000 + 1) // 2) / 10


def student_scores(section: Section, outcome: str) -> list[Fraction | None]:
    """One share of full marks per student; None when a mapped criterion is ungraded."""
    mapped = [c for c in section.criteria if outcome in c.weights]
    total = sum(c.weights[outcome] for c in mapped)
    result: list[Fraction | None] = []
    for points in section.scores.values():
        parts: list[Fraction] = []
        for criterion in mapped:
            point = points[criterion.id]
            if point is not None:
                share = Fraction(point, criterion.max_points)
                parts.append(share * criterion.weights[outcome] / total)
        result.append(sum(parts, Fraction(0)) if len(parts) == len(mapped) else None)
    return result


def outcome_record(section: Section, outcome: str, pass_mark: int, target: int) -> dict[str, Value]:
    """Empty when no student has a complete set of grades."""
    scores = student_scores(section, outcome)
    complete = [score for score in scores if score is not None]
    if not complete:
        return {}
    passed = sum(score >= Fraction(pass_mark, 100) for score in complete)
    share = Fraction(passed, len(complete))
    return {
        "attainment_pct": percent(share),
        "met_target": share >= Fraction(target, 100),
        "students_counted": len(complete),
        "students_left_out": len(scores) - len(complete),
    }


def change_record(before: dict[str, Value], after: dict[str, Value]) -> dict[str, Value]:
    """The difference of the two published values, so that a reader can check it by hand."""
    old, new = (round(float(record["attainment_pct"]) * 10) for record in (before, after))
    tenths = new - old
    direction = "up" if tenths > 0 else "down" if tenths < 0 else "same"
    return {"change_points": tenths / 10, "direction": direction}


def outcome_source(course: str, term: str, outcome: str) -> str:
    return f"{course}/{term}/{outcome}"


def change_source(course: str, outcome: str) -> str:
    return f"{course}/change/{outcome}"


def split_source(source: str) -> tuple[str, str, str]:
    """Course, term (or "change") and outcome. A model may write less, so parts can be empty."""
    course, _, rest = source.partition("/")
    middle, _, outcome = rest.rpartition("/")
    return course, middle, outcome


def all_records(department: Department) -> Records:
    """Every value that is true for a department. Outcomes without usable grades are absent."""
    records: Records = {}
    for section in department.sections:
        for outcome in section.outcomes:
            record = outcome_record(section, outcome, department.pass_mark, department.target)
            if record:
                records[outcome_source(section.course, section.term, outcome)] = record
    first, last = department.terms
    for course in department.courses:
        for outcome in {o for s in department.sections if s.course == course for o in s.outcomes}:
            before = records.get(outcome_source(course, first, outcome))
            after = records.get(outcome_source(course, last, outcome))
            if before and after:
                records[change_source(course, outcome)] = change_record(before, after)
    return records

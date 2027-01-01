from fractions import Fraction

import pytest

from abet_agent.domain import Criterion, Department, Section
from abet_agent.ingestion.calculator import all_records, outcome_record, percent


def test_hand_calculated_department(by_hand: Department) -> None:
    # 2025 SO1 = (3*C1/10 + C2/20) / 4. S1: (2.1+0.7)/4 = 0.70 passes exactly at the mark.
    # S2: (1.8+1)/4 = 0.70 passes. S3: (1.8+0.95)/4 = 0.6875 fails. S4 has no C1: left out. 2 of 3.
    # 2025 SO2 = C1/10: 0.7 passes, 0.6 and 0.6 fail, S4 left out. 1 of 3.
    # 2026 SO1: S1 left out. S2: (2.1+0.65)/4 = 0.6875 fails. S3: 0.70 passes. 1 of 2.
    # 2026 SO2: 1.0, 0.7 and 0.7 pass. 3 of 3.
    def row(pct: float, met: bool, counted: int, left: int) -> dict:
        return {
            "attainment_pct": pct,
            "met_target": met,
            "students_counted": counted,
            "students_left_out": left,
        }

    assert all_records(by_hand) == {
        "CSE100/2025-fall/SO1": row(66.7, False, 3, 1),
        "CSE100/2025-fall/SO2": row(33.3, False, 3, 1),
        "CSE100/2026-fall/SO1": row(50.0, False, 2, 1),
        "CSE100/2026-fall/SO2": row(100.0, True, 3, 0),
        "CSE100/change/SO1": {"change_points": -16.7, "direction": "down"},
        "CSE100/change/SO2": {"change_points": 66.7, "direction": "up"},
    }


@pytest.mark.parametrize(
    ("share", "shown"),
    [(Fraction(1, 16), 6.3), (Fraction(1, 3), 33.3), (Fraction(2, 3), 66.7), (Fraction(1), 100.0)],
)
def test_halves_round_up(share: Fraction, shown: float) -> None:
    assert percent(share) == shown  # 6.25 would become 6.2 with Python's round()


def test_target_uses_the_exact_share_not_the_rounded_one() -> None:
    criteria = (Criterion("C1", 10, {"SO1": 1}),)
    # 1399 of 2000 is 69.95%, shown as 70.0%, but it is below the target.
    scores = {f"S{i}": {"C1": 10 if i < 1399 else 0} for i in range(2000)}
    record = outcome_record(Section("X", "t", criteria, scores, ""), "SO1", 70, 70)
    assert (record["attainment_pct"], record["met_target"]) == (70.0, False)


def test_an_outcome_nobody_was_graded_on_has_no_record() -> None:
    section = Section("X", "t", (Criterion("C1", 10, {"SO1": 1}),), {"S1": {"C1": None}}, "")
    assert outcome_record(section, "SO1", 70, 70) == {}


def test_a_second_implementation_agrees(department: Department) -> None:
    """Integer arithmetic written separately, over every outcome of a generated department."""
    records = all_records(department)
    for section in department.sections:
        for outcome in section.outcomes:
            passed = counted = 0
            for points in section.scores.values():
                left = right = 0
                complete = True
                for c in section.criteria:
                    weight, point = c.weights.get(outcome, 0), points[c.id]
                    if weight and point is None:
                        complete = False
                    elif weight and point is not None:
                        # Every max_points divides 200.
                        left += weight * point * (200 // c.max_points) * 100
                        right += weight * 200 * department.pass_mark
                counted += complete
                passed += complete and left >= right
            record = records.get(f"{section.course}/{section.term}/{outcome}")
            if counted == 0:
                assert record is None
            else:
                assert record is not None
                assert record["attainment_pct"] == (2000 * passed + counted) // (2 * counted) / 10


def test_exactly_at_the_target_meets_it() -> None:
    criteria = (Criterion("C1", 10, {"SO1": 1}),)
    scores = {f"S{i}": {"C1": 10 if i < 7 else 0} for i in range(10)}
    assert outcome_record(Section("X", "t", criteria, scores, ""), "SO1", 70, 70)["met_target"]

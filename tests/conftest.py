import pytest

from abet_agent.data.synthetic import generate
from abet_agent.domain import Criterion, Department, Section


@pytest.fixture
def department() -> Department:
    return generate("dev-1", 101, "v2026.2", 70, 70)


@pytest.fixture
def by_hand() -> Department:
    """Small enough to work out on paper; the expected values are in test_calculator.py."""
    criteria = (Criterion("C1", 10, {"SO1": 3, "SO2": 1}), Criterion("C2", 20, {"SO1": 1}))
    before = {
        "S1": {"C1": 7, "C2": 14},
        "S2": {"C1": 6, "C2": 20},
        "S3": {"C1": 6, "C2": 19},
        "S4": {"C1": None, "C2": 20},
    }
    after = {"S1": {"C1": 10, "C2": None}, "S2": {"C1": 7, "C2": 13}, "S3": {"C1": 7, "C2": 14}}
    return Department(
        "hand",
        "1",
        70,
        70,
        (
            Section("CSE100", "2025-fall", criteria, before, "Note one."),
            Section("CSE100", "2026-fall", criteria, after, "Note two."),
        ),
    )

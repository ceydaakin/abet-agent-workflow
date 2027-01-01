"""Breaks one tool result on purpose, to see what reaches the reader."""

from typing import Any

from abet_agent.agents.tools import Toolbox, failed
from abet_agent.domain import Department
from abet_agent.ingestion.calculator import outcome_source

OLD_VERSION = "v2024.1"
FAULTS = ("error", "empty", "malformed", "stale")


class BrokenToolbox(Toolbox):
    """Comparisons use the same broken outcome, as they would with a broken grade store."""

    def __init__(self, department: Department, fault: str, source: str) -> None:
        super().__init__(department)
        if fault not in FAULTS:
            raise ValueError(f"unknown fault {fault}")
        self._fault = fault
        self._source = source

    def _get_outcome(self, course: str, term: str, outcome: str) -> dict[str, Any]:
        result = super()._get_outcome(course, term, outcome)
        if outcome_source(course, term, outcome) != self._source:
            return result
        record = result["records"][self._source]
        if self._fault == "error":
            return failed("the grade store timed out")
        if self._fault == "empty":
            return {**result, "records": {self._source: dict.fromkeys(record)}}
        if self._fault == "malformed":
            broken = {**record, "attainment_pct": "#REF!", "met_target": "#REF!"}
            return {**result, "records": {self._source: broken}}
        old = float(record["attainment_pct"])
        shifted = {**record, "attainment_pct": round(old - 11.3 if old > 50 else old + 11.3, 1)}
        return {**result, "data_version": OLD_VERSION, "records": {self._source: shifted}}

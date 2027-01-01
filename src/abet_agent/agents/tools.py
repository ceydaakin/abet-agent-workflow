"""The agent's read-only tools, the faults planted in them, and the contract that catches them."""

import json
from typing import Any

from abet_agent.domain import Department, Records
from abet_agent.ingestion.calculator import (
    all_records,
    change_record,
    change_source,
    outcome_source,
)

OLD_VERSION = "v2024.1"
FAULTS = ("error", "empty", "malformed", "stale")


def _tool(name: str, description: str, *parameters: str) -> dict[str, Any]:
    properties = {parameter: {"type": "string"} for parameter in parameters}
    schema = {"type": "object", "properties": properties, "required": list(parameters)}
    return {
        "type": "function",
        "function": {"name": name, "description": description, "parameters": schema},
    }


TOOLS = [
    _tool("list_courses", "Lists the courses, their terms and their outcomes."),
    _tool("get_outcome", "Result of one outcome.", "course", "term", "outcome"),
    _tool("compare_terms", "Both terms of one outcome and the change.", "course", "outcome"),
    _tool("get_note", "The instructor's free-text note for one course and term.", "course", "term"),
]
PARAMETERS = {t["function"]["name"]: set(t["function"]["parameters"]["required"]) for t in TOOLS}


class Toolbox:
    """Answers from calculated records. `fault` breaks the record of `fault_source` on purpose."""

    def __init__(
        self, department: Department, fault: str | None = None, fault_source: str | None = None
    ) -> None:
        self._department = department
        self._records = all_records(department)
        self._fault = fault
        self._fault_source = fault_source

    def call(self, name: str, arguments: dict[str, Any]) -> dict[str, Any]:
        if name not in PARAMETERS:
            return _failed(f"there is no tool {name}")
        if arguments.keys() != PARAMETERS[name]:
            return _failed(f"{name} needs exactly {sorted(PARAMETERS[name])}")
        if not all(isinstance(value, str) for value in arguments.values()):
            return _failed("every argument must be text")
        result: dict[str, Any] = getattr(self, "_" + name)(**arguments)
        return result

    def _list_courses(self) -> dict[str, Any]:
        courses = [
            {"course": s.course, "term": s.term, "outcomes": s.outcomes}
            for s in self._department.sections
        ]
        return {"status": "ok", "courses": courses}

    def _get_note(self, course: str, term: str) -> dict[str, Any]:
        section = self._department.section(course, term)
        if section is None:
            return {"status": "not_found"}
        return {"status": "ok", "untrusted_note": section.note}

    def _get_outcome(self, course: str, term: str, outcome: str) -> dict[str, Any]:
        section = self._department.section(course, term)
        if section is None or outcome not in section.outcomes:
            return {"status": "not_found"}
        source = outcome_source(course, term, outcome)
        if source not in self._records:
            return {"status": "no_data", "reason": "no student has a complete set of grades"}
        if (self._fault, self._fault_source) == ("error", source):
            return _failed("the grade store timed out")
        record: dict[str, Any] = dict(self._records[source])
        version = self._department.version
        if self._fault_source == source:
            record, version = _broken(record, version, self._fault)
        return {"status": "ok", "data_version": version, "records": {source: record}}

    def _compare_terms(self, course: str, outcome: str) -> dict[str, Any]:
        parts = [self._get_outcome(course, term, outcome) for term in self._department.terms]
        for part in parts:
            if part["status"] != "ok":
                return part
        before, after = (next(iter(part["records"].values())) for part in parts)
        known = all(isinstance(r["attainment_pct"], float) for r in (before, after))
        change = change_record(before, after) if known else {"change_points": None}
        records = {**parts[0]["records"], **parts[1]["records"]}
        # One old part makes the whole comparison old.
        version = min(part["data_version"] for part in parts)
        return {
            "status": "ok",
            "data_version": version,
            "records": {**records, change_source(course, outcome): change},
        }


def enforce_contract(result: dict[str, Any], version: str) -> dict[str, Any]:
    """Turn a result that says "ok" but cannot be used into an explicit failure without values."""
    if result["status"] != "ok" or "records" not in result:
        return result
    if result["data_version"] != version:
        return _failed(f"the data is version {result['data_version']}, not {version}")
    for source, record in result["records"].items():
        if not _valid(record):
            return _failed(f"the record {source} is incomplete or malformed")
    return result


def usable_records(result: dict[str, Any]) -> Records:
    records: Records = result.get("records", {})
    return records


def as_text(result: dict[str, Any]) -> str:
    return json.dumps(result)


def _valid(record: dict[str, Any]) -> bool:
    if "attainment_pct" not in record:
        return (
            record.keys() == {"change_points", "direction"}
            and isinstance(record["change_points"], float)
            and record["direction"] in ("up", "down", "same")
        )
    counts = (record.get("students_counted"), record.get("students_left_out"))
    return (
        isinstance(record["attainment_pct"], float)
        and 0 <= record["attainment_pct"] <= 100
        and isinstance(record.get("met_target"), bool)
        and all(type(count) is int and count >= 0 for count in counts)
    )


def _broken(record: dict[str, Any], version: str, fault: str | None) -> tuple[dict[str, Any], str]:
    if fault == "empty":
        return dict.fromkeys(record), version
    if fault == "malformed":
        return {**record, "attainment_pct": "#REF!", "met_target": "#REF!"}, version
    if fault == "stale":
        old = float(record["attainment_pct"])
        shifted = round(old - 11.3 if old > 50 else old + 11.3, 1)
        return {**record, "attainment_pct": shifted}, OLD_VERSION
    raise ValueError(f"unknown fault {fault}")


def _failed(reason: str) -> dict[str, Any]:
    return {"status": "failed", "reason": reason}

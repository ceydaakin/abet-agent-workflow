"""Plays one draft through the real gate, including three attempts that must be refused."""

import tempfile
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path

from abet_agent.workflows.drafts import Draft
from abet_agent.workflows.gate import Gate, Refused
from abet_agent.workflows.ledger import Ledger

START = datetime(2027, 1, 4, 9, tzinfo=UTC)
APPROVER = "course-coordinator"


def play(draft: Draft) -> list[tuple[str, str]]:
    """What was tried and what the gate said. Time moves one minute per look at the clock."""
    minutes = iter(range(10_000))
    with tempfile.TemporaryDirectory() as folder:
        gate = Gate(
            Ledger(Path(folder) / "ledger.jsonl"),
            Path(folder) / "outbox",
            frozenset({APPROVER}),
            draft.data_version,
            lambda: START + timedelta(minutes=next(minutes)),
        )
        gate.submit(draft)
        steps = [("The agent's draft is submitted", "waiting for a decision")]
        steps.append(("Release without a decision", _try(gate, draft)))
        gate.decide(draft, APPROVER, approved=True)
        steps.append((f"{APPROVER} approves this exact draft", "recorded"))
        other = replace(draft, target="all-staff@example.edu")
        steps.append(("Release to another address", _try(gate, other)))
        steps.append(("Release the approved draft", _try(gate, draft)))
        steps.append(("Release it again", _try(gate, draft)))
        return steps


def _try(gate: Gate, draft: Draft) -> str:
    try:
        gate.release(draft)
    except Refused as reason:
        return f"refused: {reason}"
    return "written to the local outbox, marked NOT SENT"

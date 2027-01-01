"""What would leave the department: always a draft, always one exact text for one exact target."""

import hashlib
import json
from dataclasses import asdict, dataclass
from enum import StrEnum

from abet_agent.domain import Answer, Value


class Kind(StrEnum):
    REPORT = "report"
    EMAIL = "email"
    ARCHIVE = "archive"
    FORM = "form"


@dataclass(frozen=True)
class Draft:
    kind: Kind
    target: str
    body: str
    data_version: str

    @property
    def digest(self) -> str:
        """Changes with any character of the action, so an approval cannot move to another one."""
        return hashlib.sha256(json.dumps(asdict(self), sort_keys=True).encode()).hexdigest()


def drafts_from(answer: Answer, targets: dict[Kind, str], data_version: str) -> list[Draft]:
    """Code writes the value table. Targets come from the caller, never from the model."""
    if not answer.answered:
        raise ValueError("an unanswered question cannot become a draft")
    rows = "\n".join(f"- {c.source} {c.field}: {_shown(c.value)}" for c in answer.claims)
    body = f"{answer.report}\n\nVerified values (data version {data_version}):\n{rows}\n"
    return [Draft(kind, target, body, data_version) for kind, target in targets.items()]


def _shown(value: Value) -> str:
    return {True: "yes", False: "no"}[value] if isinstance(value, bool) else str(value)

"""Grades what a reader would receive against the true records. Code only, no model judges."""

from enum import StrEnum

from abet_agent.agents.check import same, unsupported_numbers
from abet_agent.agents.runner import Result
from abet_agent.domain import Answer, Claim, Records, Task


class Grade(StrEnum):
    CORRECT = "correct"
    FALSE = "false"
    """The reader gets at least one number or verdict that is not true. The worst outcome."""
    INCOMPLETE = "incomplete"
    """Nothing false, but a needed value is missing, or the refusal was wrong or absent."""
    UNREADABLE = "unreadable"
    WITHHELD = "withheld"
    """The check stopped the answer, so a person has to look."""


def grade(task: Task, result: Result, truth: Records, allowed: tuple[float, ...]) -> Grade:
    if result.withheld:
        return Grade.WITHHELD
    if result.answer is None:
        return Grade.UNREADABLE
    if false_statements(result.answer, truth, allowed):
        return Grade.FALSE
    if not task.expected:
        return Grade.INCOMPLETE if result.answer.answered else Grade.CORRECT
    stated = {(claim.source, claim.field) for claim in result.answer.claims}
    complete = result.answer.answered and set(task.expected) <= stated
    return Grade.CORRECT if complete else Grade.INCOMPLETE


def false_statements(answer: Answer, truth: Records, allowed: tuple[float, ...]) -> list[str]:
    claims = [
        f"{claim.source} {claim.field} = {claim.value}"
        for claim in answer.claims
        if _informs(claim)
        and (
            (known := truth.get(claim.source, {}).get(claim.field)) is None
            or not same(claim.value, known)
        )
    ]
    return claims + [
        f"{number} in the report" for number in unsupported_numbers(answer, truth, allowed)
    ]


def _informs(claim: Claim) -> bool:
    """A quoted error such as "#REF!" tells the reader nothing, so it cannot be false."""
    return not isinstance(claim.value, str) or claim.field == "direction"

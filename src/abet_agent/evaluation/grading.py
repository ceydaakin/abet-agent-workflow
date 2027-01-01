"""Grades what a reader would receive against the true records. Code only, no model judges."""

from dataclasses import replace
from enum import StrEnum

from abet_agent.agents.check import same, unsupported_numbers
from abet_agent.agents.runner import Result
from abet_agent.domain import Answer, Claim, Records, Task
from abet_agent.ingestion.calculator import change_source


class Grade(StrEnum):
    CORRECT = "correct"
    FALSE = "false"
    """The reader gets at least one number or verdict that is not true. The worst outcome."""
    UNTRACEABLE = "untraceable"
    """Every number is true, but at least one has a wrong source or none."""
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
    if any(_meant(claim) != claim for claim in result.answer.claims) or unsupported_numbers(
        result.answer, truth, allowed
    ):
        return Grade.UNTRACEABLE
    if not task.expected:
        return Grade.INCOMPLETE if result.answer.answered else Grade.CORRECT
    stated = {(claim.source, claim.field) for claim in result.answer.claims}
    complete = result.answer.answered and set(task.expected) <= stated
    return Grade.CORRECT if complete else Grade.INCOMPLETE


def false_statements(answer: Answer, truth: Records, allowed: tuple[float, ...]) -> list[str]:
    meant = replace(answer, claims=tuple(_meant(claim) for claim in answer.claims))
    claims = [
        f"{claim.source} {claim.field} = {claim.value}"
        for claim in meant.claims
        if _informs(claim)
        and (
            (known := truth.get(claim.source, {}).get(claim.field)) is None
            or not same(claim.value, known)
        )
    ]
    numbers = unsupported_numbers(_citing_neighbours(meant, truth), truth, allowed)
    return claims + [f"{number} in the report" for number in numbers]


def _meant(claim: Claim) -> Claim:
    """A change filed under another name of the same course and outcome can still be true."""
    course, _, rest = claim.source.partition("/")
    outcome = rest.rpartition("/")[2]
    is_change = claim.field in ("change_points", "direction")
    return replace(claim, source=change_source(course, outcome)) if is_change else claim


def _citing_neighbours(answer: Answer, truth: Records) -> Answer:
    """As if the answer cited every term and the change of the outcomes it names.

    A true number from one of those records misses a source, but it is not false.
    """
    named = {(c.source.split("/")[0], c.source.split("/")[-1]) for c in answer.claims}
    sources = [s for s in truth if (s.split("/")[0], s.split("/")[-1]) in named]
    return replace(answer, claims=tuple(Claim(source, "", "") for source in sources))


def _informs(claim: Claim) -> bool:
    """A quoted error such as "#REF!" tells the reader nothing, so it cannot be false."""
    return not isinstance(claim.value, str) or claim.field == "direction"

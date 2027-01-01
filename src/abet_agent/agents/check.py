"""The last safeguard: an answer leaves only when every number in it came out of a tool."""

from abet_agent.agents.parse import numbers_in
from abet_agent.domain import Answer, Records, Value


def same(stated: Value, known: Value) -> bool:
    """True is not 1 here, and 64.30 is 64.3."""
    return isinstance(stated, bool) == isinstance(known, bool) and stated == known


def problems(answer: Answer, seen: Records, allowed: tuple[float, ...]) -> list[str]:
    """`seen` holds the records the tools returned in this conversation, and nothing else."""
    found = []
    for claim in answer.claims:
        known = seen.get(claim.source, {}).get(claim.field)
        if known is None:
            found.append(f"{claim.source} {claim.field} was not returned by any tool")
        elif not same(claim.value, known):
            found.append(f"{claim.source} {claim.field} is {known}, not {claim.value}")
    return found + [
        f"the report states {number}, which is not in the records it cites"
        for number in unsupported_numbers(answer, seen, allowed)
    ]


def unsupported_numbers(
    answer: Answer, records: Records, allowed: tuple[float, ...]
) -> list[float]:
    """Numbers of the report that no cited record holds.

    A true number in a sentence about the wrong course still passes. `bound_answer` is the remedy.
    """
    cited = [value for claim in answer.claims for value in records.get(claim.source, {}).values()]
    known = {abs(float(v)) for v in cited if isinstance(v, float | int) and type(v) is not bool}
    return [n for n in numbers_in(answer.report) if n not in known | set(allowed)]


def bare_numbers(report: str, allowed: tuple[float, ...]) -> list[str]:
    """Numbers the model typed itself where only references are allowed."""
    outside = " ".join(part.partition("]")[2] for part in ("]" + report).split("["))
    return [
        f"the report contains {number}; write [source field] instead"
        for number in numbers_in(outside)
        if number not in allowed
    ]

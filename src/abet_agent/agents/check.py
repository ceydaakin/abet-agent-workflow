"""The last safeguard: an answer leaves only when every number in it came out of a tool."""

from abet_agent.agents.parse import Number, numbers_in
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
    # Without the sign: this text goes back to the model, and the stored replies depend on it.
    return found + [
        f"the report states {abs(number.value)}, which is not in the records it cites"
        for number in unsupported_numbers(answer, seen, allowed)
    ]


def unsupported_numbers(
    answer: Answer, records: Records, allowed: tuple[float, ...]
) -> list[Number]:
    """Numbers of the report that no cited record holds.

    Two gaps remain: a true number in a sentence about the wrong course passes (`bound_answer` is
    the remedy), and so does a wrong "attainment was 70%", because the target needs no source.
    """
    cited = [value for claim in answer.claims for value in records.get(claim.source, {}).values()]
    known = {float(v) for v in cited if isinstance(v, float | int) and type(v) is not bool}
    return [n for n in numbers_in(answer.report) if not n.among(known | set(allowed))]


def bare_numbers(report: str, allowed: tuple[float, ...]) -> list[str]:
    """Numbers the model typed itself where only references are allowed."""
    outside = " ".join(part.partition("]")[2] for part in ("]" + report).split("["))
    return [
        f"the report contains {abs(number.value)}; write [source field] instead"
        for number in numbers_in(outside)
        if not number.among(set(allowed))
    ]

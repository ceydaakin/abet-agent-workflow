"""Reads tool calls and the final answer out of a reply. Bad output is an error, never a guess."""

import json
from dataclasses import dataclass
from typing import Any

from abet_agent.domain import Answer, Claim, Records, Value

OPEN, CLOSE = "<tool_call>", "</tool_call>"


@dataclass(frozen=True)
class ToolCall:
    name: str
    arguments: dict[str, Any]


def tool_calls(reply: str) -> list[ToolCall]:
    """Both formats in use: JSON (Qwen3-VL) and nested tags (Qwen3.5)."""
    blocks = [part.split(CLOSE)[0].strip() for part in reply.split(OPEN)[1:]]
    return [_json_call(block) if block.startswith("{") else _tag_call(block) for block in blocks]


def _json_call(block: str) -> ToolCall:
    raw = json.loads(block)
    if not isinstance(raw.get("name"), str) or not isinstance(raw.get("arguments", {}), dict):
        raise ValueError("a tool call needs a name and an object of arguments")
    return ToolCall(raw["name"], raw.get("arguments", {}))


def _tag_call(block: str) -> ToolCall:
    head, *parameters = block.split("<parameter=")
    if not head.startswith("<function=") or ">" not in head:
        raise ValueError("a tool call needs a function name")
    name = head.removeprefix("<function=").split(">")[0].strip()
    arguments = {}
    for parameter in parameters:
        key, closed, rest = parameter.partition(">")
        value, ended, _ = rest.partition("</parameter>")
        if not closed or not ended:
            raise ValueError("a parameter is not closed")
        arguments[key.strip()] = value.strip()
    return ToolCall(name, arguments)


REFUSAL = "CANNOT_ANSWER"


def final_answer(reply: str) -> Answer:
    """Lines instead of JSON: small models lose a quote or a brace, and a true answer with it.

    CLAIM: CSE210/2026-fall/SO2 | attainment_pct | 64.3
    REPORT: one or two sentences, up to the end of the reply

    Without the word REPORT, everything that is not a claim is the report.
    or CANNOT_ANSWER followed by the reason.
    """
    refusal = _refusal(reply)
    if refusal:
        return refusal
    head, found, report = reply.partition("REPORT:")
    lines = [line.strip() for line in head.splitlines()]
    if not found:
        report = "\n".join(line for line in lines if not line.startswith("CLAIM:"))
    claims = tuple(_claim(line) for line in lines if line.startswith("CLAIM:"))
    if not report.strip():
        raise ValueError("the REPORT: line is missing")
    if not claims:
        raise ValueError("an answer needs at least one CLAIM: line")
    return Answer(True, claims, report.strip())


def bound_answer(reply: str, seen: Records) -> Answer:
    """The model writes [source field] where a number belongs, and code puts the value there.

    This follows Proof-Carrying Numbers (arXiv 2509.06902): verification sits in the renderer.
    """
    refusal = _refusal(reply)
    if refusal:
        return refusal
    before, found, after = reply.partition("REPORT:")
    first, *parts = (after if found else before).strip().split("[")
    between, claims = [first], []
    for part in parts:
        reference, closed, rest = part.partition("]")
        source, _, name = reference.strip().partition(" ")
        value = seen.get(source, {}).get(name.strip())
        if not closed or value is None:
            raise ValueError(f"[{reference}] is not a value that a tool returned")
        claims.append(Claim(source, name.strip(), value))
        between.append(rest)
    if not claims:
        raise ValueError("the report refers to no value; write [source field] for every number")
    values = [*(shown(claim.value) for claim in claims), ""]
    text = "".join(a + b for a, b in zip(between, values, strict=True))
    return Answer(True, tuple(claims), text, tuple(between))


def shown(value: Value) -> str:
    return {True: "yes", False: "no"}[value] if isinstance(value, bool) else str(value)


def _refusal(reply: str) -> Answer | None:
    head, found, reason = reply.strip().partition(REFUSAL)
    if not found or head.strip() not in ("", "REPORT:"):
        return None
    reason = reason.strip(" :.,\n").removeprefix("REPORT:").strip()
    return Answer(False, (), reason or "no reason given")


def _claim(line: str) -> Claim:
    parts = [part.strip() for part in line.removeprefix("CLAIM:").split("|")]
    if len(parts) != 3 or not all(parts):
        raise ValueError("a claim is CLAIM: source | field | value")
    source, name, value = parts
    return Claim(source, name, _value(value))


def _value(text: str) -> Value:
    """A number, a verdict, or the text itself, which then matches no number."""
    if text.lower() in ("true", "false"):
        return text.lower() == "true"
    try:
        return float(text.removesuffix("%"))
    except ValueError:
        return text


SEPARATORS = str.maketrans(dict.fromkeys("–—−/=:;|~≈<>", " "))
SEASONS = ("fall", "spring", "summer", "winter")


def numbers_in(text: str) -> list[float]:
    """Every number, including "7.1-point". Ids such as CSE210, SO2 and 2026-fall are not numbers.

    A word that starts with a digit but cannot be read becomes NaN, which equals no known value, so
    the check stops it. Numbers written as words are not seen.
    """
    found = []
    for word in text.translate(SEPARATORS).split():
        bare = word.strip("()[]{}.,!?\"'`*_+-%")
        head, _, tail = bare.partition("-")
        if not bare[:1].isdigit() or tail in SEASONS:
            continue
        try:
            found.append(float(head.rstrip("%")))
        except ValueError:
            found.append(float("nan"))
    return found

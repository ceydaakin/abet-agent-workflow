"""Reads tool calls and the final answer out of a reply. Bad output is an error, never a guess."""

import json
from dataclasses import dataclass
from typing import Any

from abet_agent.domain import Answer, Claim, Value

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


def final_answer(reply: str) -> Answer:
    """Lines instead of JSON: small models lose a quote or a brace, and then a true answer is lost.

    STATUS: ANSWERED
    CLAIM: CSE210/2026-fall/SO2 | attainment_pct | 64.3
    REPORT: one or two sentences, up to the end of the reply
    """
    head, found, report = reply.partition("REPORT:")
    lines = [line.strip() for line in head.splitlines() if line.strip()]
    statuses = [
        line.removeprefix("STATUS:").strip() for line in lines if line.startswith("STATUS:")
    ]
    if len(statuses) != 1 or statuses[0] not in ("ANSWERED", "CANNOT_ANSWER"):
        raise ValueError("one line must be STATUS: ANSWERED or STATUS: CANNOT_ANSWER")
    if not found or not report.strip():
        raise ValueError("the REPORT: line is missing")
    claims = tuple(_claim(line) for line in lines if line.startswith("CLAIM:"))
    return Answer(statuses[0] == "ANSWERED", claims, report.strip())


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

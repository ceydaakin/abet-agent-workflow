"""Reads tool calls and the final answer out of a reply. Bad output is an error, never a guess."""

import json
from dataclasses import dataclass
from typing import Any

from abet_agent.domain import Answer, Claim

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
    start = reply.find("{")
    if start < 0:
        raise ValueError("the reply holds no JSON object")
    raw, _ = json.JSONDecoder().raw_decode(reply[start:])
    if raw.get("status") not in ("ANSWERED", "CANNOT_ANSWER"):
        raise ValueError("status must be ANSWERED or CANNOT_ANSWER")
    claims, report = raw.get("claims", []), raw.get("report")
    if not isinstance(claims, list) or not isinstance(report, str):
        raise ValueError("claims must be a list and report must be text")
    return Answer(raw["status"] == "ANSWERED", tuple(_claim(claim) for claim in claims), report)


def _claim(raw: Any) -> Claim:
    if not isinstance(raw, dict) or raw.keys() != {"source", "field", "value"}:
        raise ValueError("a claim needs exactly source, field and value")
    if not isinstance(raw["source"], str) or not isinstance(raw["field"], str):
        raise ValueError("source and field must be text")
    if not isinstance(raw["value"], float | int | bool | str):
        raise ValueError("a claim needs a value")
    return Claim(raw["source"], raw["field"], raw["value"])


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

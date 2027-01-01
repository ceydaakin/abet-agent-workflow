import pytest

from abet_agent.agents.parse import ToolCall, final_answer, numbers_in, tool_calls
from abet_agent.domain import Claim

CALL = ToolCall("get_outcome", {"course": "CSE1", "term": "2026-fall", "outcome": "SO2"})


def test_both_tool_call_formats() -> None:
    as_json = (
        '<tool_call>\n{"name": "get_outcome", "arguments": '
        '{"course": "CSE1", "term": "2026-fall", "outcome": "SO2"}}\n</tool_call>'
    )
    as_tags = (
        "I will look.\n<tool_call>\n<function=get_outcome>\n"
        "<parameter=course>\nCSE1\n</parameter>\n"
        "<parameter=term>\n2026-fall\n</parameter>\n<parameter=outcome>\nSO2\n</parameter>\n"
        "</function>\n</tool_call>"
    )
    no_arguments = "<tool_call>\n<function=list_courses>\n</function>\n</tool_call>"
    assert tool_calls(as_json) == tool_calls(as_tags) == [CALL]
    assert tool_calls(as_json + "\n" + as_tags) == [CALL, CALL]
    assert tool_calls(no_arguments) == [ToolCall("list_courses", {})]
    assert tool_calls("No call here.") == []


@pytest.mark.parametrize(
    "block",
    [
        "{broken",
        '{"arguments": {}}',
        '{"name": "x", "arguments": []}',
        "get_outcome(CSE1)",
        "<function=x>\n<parameter=course>\nCSE1",
    ],
)
def test_broken_tool_calls_are_errors(block: str) -> None:
    with pytest.raises(ValueError):
        tool_calls(f"<tool_call>\n{block}\n</tool_call>")


def test_final_answer() -> None:
    reply = (
        "Here it is.\nSTATUS: ANSWERED\nCLAIM: a/b/c | attainment_pct | 64.3%\n"
        "CLAIM: a/b/c | met_target | True\nCLAIM: a/change/c | direction | up\n\n"
        "REPORT: It was 64.3%.\nIt rose."
    )
    answer = final_answer(reply)
    assert (answer.answered, answer.report) == (True, "It was 64.3%.\nIt rose.")
    assert answer.claims == (
        Claim("a/b/c", "attainment_pct", 64.3),
        Claim("a/b/c", "met_target", True),
        Claim("a/change/c", "direction", "up"),
    )


@pytest.mark.parametrize(
    "reply",
    [
        "The attainment was 64.3%.",
        "STATUS: ANSWERED\nCLAIM: a | b | 1",
        "STATUS: ANSWERED\nREPORT:  ",
        "STATUS: MAYBE\nREPORT: x",
        "STATUS: ANSWERED\nSTATUS: CANNOT_ANSWER\nREPORT: x",
        "STATUS: ANSWERED\nCLAIM: a | 1\nREPORT: x",
        "STATUS: ANSWERED\nCLAIM: a | b | \nREPORT: x",
        "REPORT: x\nSTATUS: ANSWERED",
    ],
)
def test_unreadable_answers_are_errors(reply: str) -> None:
    with pytest.raises(ValueError):
        final_answer(reply)


def test_numbers_in_text() -> None:
    text = "In 2026-fall, SO2 of CSE210 fell from 71.4% to (64.3%), -7.1 points; target: 70%."
    assert numbers_in(text) == [71.4, 64.3, 7.1, 70.0]
    assert numbers_in("SO2/SO3: 50.0%/60.0%, 40–45") == [50.0, 60.0, 40.0, 45.0]
    assert numbers_in("a 7.1-point drop and a 3.0-percentage-point rise") == [7.1, 3.0]
    assert numbers_in("SO2=64.3% (~64.3), **64.3%** at 64.3%-level") == [64.3] * 4


def test_numbers_that_cannot_be_read_match_nothing() -> None:
    for text in ("64,3%", "64.3pp", "1.2.3"):
        (number,) = numbers_in(text)
        assert number != number

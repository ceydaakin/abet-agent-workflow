import pytest

from abet_agent.agents.parse import (
    ToolCall,
    bound_answer,
    final_answer,
    numbers_in,
    tool_calls,
)
from abet_agent.domain import Answer, Claim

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
        "Here it is.\nCLAIM: a/b/c | attainment_pct | 64.3%\n"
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
        "CANNOT_ANSWER: the tool failed.",
        "CANNOT_ANSWER\nREPORT: the tool failed",
        "REPORT: CANNOT_ANSWER the tool failed",
    ],
)
def test_refusals(reply: str) -> None:
    assert final_answer(reply) == bound_answer(reply, {}) == Answer(False, (), "the tool failed")


@pytest.mark.parametrize(
    "reply",
    [
        "The attainment was 64.3%.",
        "REPORT: It was 64.3%.",
        "CLAIM: a | b | 1",
        "CLAIM: a | b | 1\nREPORT:  ",
        "CLAIM: a | 1\nREPORT: x",
        "CLAIM: a | b | \nREPORT: x",
        "It was 64.3%, but CANNOT_ANSWER more.",
    ],
)
def test_unreadable_answers_are_errors(reply: str) -> None:
    with pytest.raises(ValueError):
        final_answer(reply)


@pytest.mark.parametrize("reply", ["It rose.\n\nCLAIM: a | b | 1", "CLAIM: a | b | 1\n\nIt rose."])
def test_the_report_may_miss_its_label(reply: str) -> None:
    answer = final_answer(reply)
    assert (answer.report.strip(), len(answer.claims)) == ("It rose.", 1)


SEEN = {"a/b/c": {"attainment_pct": 64.3, "met_target": False}}


def test_references_become_values() -> None:
    reply = "REPORT: It was [a/b/c attainment_pct]%. Target met: [a/b/c met_target]."
    answer = bound_answer(reply, SEEN)
    assert answer.report == "It was 64.3%. Target met: no."
    assert answer.between == ("It was ", "%. Target met: ", ".")
    assert bound_answer(reply.removeprefix("REPORT: "), SEEN) == answer
    assert answer.claims == (
        Claim("a/b/c", "attainment_pct", 64.3),
        Claim("a/b/c", "met_target", False),
    )


@pytest.mark.parametrize(
    "report",
    [
        "It was [a/b/x attainment_pct].",
        "It was [a/b/c change_points].",
        "It was [a/b/c].",
        "It was [a/b/c attainment_pct",
        "It was fine.",
        "",
    ],
)
def test_references_to_nothing_are_errors(report: str) -> None:
    with pytest.raises(ValueError):
        bound_answer(f"REPORT: {report}", SEEN)


def values(text: str) -> list[float]:
    return [number.value for number in numbers_in(text)]


def test_numbers_in_text() -> None:
    text = "In 2026-fall, SO2 of CSE210 (v2026.2) fell from 71.4% to (64.3%), -7.1; target: 70%."
    assert values(text) == [71.4, 64.3, -7.1, 70.0]
    assert values("SO2/SO3: 50.0%/60.0%, 40–45") == [50.0, 60.0, 40.0, 45.0]
    assert values("a 7.1-point drop and a 3.0-percentage-point rise") == [7.1, 3.0]
    assert values("CSE210-SO2, 2026-spring.") == []
    assert values("In Fall 2026, and in 2025 fall.") == []
    assert values("in 2026 it rose") == [2026.0]


@pytest.mark.parametrize(
    "text",
    [
        "“96.5%”",
        "→96.5%",
        "≥96.5%",
        "±96.5",
        "$96.5",
        "SO2=96.5%",
        "**96.5%**",
        "(~96.5)",
        "96.5pp",
    ],
)
def test_symbols_do_not_hide_a_number(text: str) -> None:
    (number,) = numbers_in(text)
    assert number.value == 96.5 or number.value != number.value


def test_both_ends_of_a_range_count() -> None:
    assert values("70-96.5%") == values("70–96.5%") == [70.0, 96.5]
    assert values("70%–96.5%") == [70.0, 96.5]


@pytest.mark.parametrize(
    "text", ["64,3%", "1.2.3", "approx.96.5%", "x96.5", "v96.5", "so2", "2026-27a"]
)
def test_numbers_that_cannot_be_read_match_nothing(text: str) -> None:
    assert any(not number.among({64.3, 96.5, 2.0, 2026.0}) for number in numbers_in(text))


def test_an_explicit_sign_must_agree() -> None:
    (plain,), (plus,), (minus,) = map(numbers_in, ("16.7", "+16.7", "−16.7"))
    assert plain.among({-16.7}) and minus.among({-16.7})
    assert not plus.among({-16.7}) and not minus.among({16.7})


@pytest.mark.parametrize(
    "text",
    ["in Fall 2026-96.5%", "2026-96.5 fall", "2026-fall-96.5%", "fall 2026–96.5%", "2026-27 fall"],
)
def test_a_number_joined_to_a_term_still_counts(text: str) -> None:
    assert any(not number.among({50.0}) for number in numbers_in(text))


@pytest.mark.parametrize(
    "text", ["in Fall 2026.", "2026 fall", "(2026-fall)", "Fall – 2026", "Fall–2026"]
)
def test_a_term_is_not_a_number(text: str) -> None:
    assert numbers_in(text) == []


@pytest.mark.parametrize("text", ["a change of –16.7", "(–16.7)", "–16.7"])
def test_a_leading_en_dash_is_a_minus(text: str) -> None:
    (number,) = numbers_in(text)
    assert number.among({-16.7}) and not number.among({16.7})


def test_a_detached_plus_is_a_sign_but_a_detached_dash_is_punctuation() -> None:
    (plus,), (dash,) = map(numbers_in, ("a change of + 16.7", "SO2 - 16.7%"))
    assert plus.among({16.7}) and not plus.among({-16.7})
    assert dash.among({16.7})

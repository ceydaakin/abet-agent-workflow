import json
from typing import Any

import pytest

from abet_agent.agents.check import problems, unsupported_numbers
from abet_agent.agents.runner import Setup, run_task
from abet_agent.agents.tools import Toolbox, enforce_contract
from abet_agent.domain import Answer, Claim, Department, Records, Task
from abet_agent.evaluation.faults import FAULTS, BrokenToolbox
from abet_agent.evaluation.grading import Grade, grade
from abet_agent.ingestion.calculator import all_records

SOURCE = "CSE100/2026-fall/SO1"
LIMITS = (70.0, 70.0)
QUESTION = "What was the attainment of SO1 in CSE100 in 2026-fall?"
TASK = Task("t", "hand", "lookup", QUESTION, ((SOURCE, "attainment_pct"),))


def call(name: str = "get_outcome", **arguments: str) -> str:
    wanted = arguments or {"course": "CSE100", "term": "2026-fall", "outcome": "SO1"}
    return f"<tool_call>{json.dumps({'name': name, 'arguments': wanted})}</tool_call>"


def says(value: Any, report: str, source: str = SOURCE) -> str:
    return f"CLAIM: {source} | attainment_pct | {value}\nREPORT: {report}"


def refuses(reason: str) -> str:
    return f"CANNOT_ANSWER: {reason}"


class Script:
    """A stand-in model that says its lines in order and remembers what it was shown."""

    def __init__(self, *lines: str) -> None:
        self.lines = list(lines)
        self.shown: list[list[dict]] = []

    def ask(self, messages: list[dict], tools: list[dict]) -> str:
        self.shown.append(messages)
        return self.lines.pop(0)


def graded(task: Task, setup: Setup, department: Department, script: Script) -> Grade:
    broken = (
        BrokenToolbox(department, task.fault, task.fault_source)
        if task.fault and task.fault_source
        else None
    )
    result = run_task(task.question, setup, department, script.ask, 6, broken)
    return grade(task, result, all_records(department), LIMITS)


@pytest.mark.parametrize("setup", [Setup.TOOLS, Setup.CONTRACT, Setup.CHECKED])
def test_a_true_answer_passes_everywhere(by_hand: Department, setup: Setup) -> None:
    script = Script(call(), says(50.0, "SO1 attainment was 50.0%, below the 70% target."))
    assert graded(TASK, setup, by_hand, script) is Grade.CORRECT


@pytest.mark.parametrize(
    "lie",
    [
        says(55.0, "SO1 attainment was 55.0%."),
        says(50.0, "SO1 attainment was 55.0%."),
        says(50.0, "SO1 attainment was 50.0%.", source="CSE100/2025-fall/SO1"),
        "REPORT: SO1 attainment was good.",
    ],
)
def test_the_check_withholds_what_tools_never_returned(by_hand: Department, lie: str) -> None:
    assert graded(TASK, Setup.CHECKED, by_hand, Script(call(), lie, lie)) is Grade.WITHHELD
    assert graded(TASK, Setup.CONTRACT, by_hand, Script(call(), lie)) is not Grade.CORRECT


def test_one_correction_is_allowed_and_told_why(by_hand: Department) -> None:
    script = Script(call(), says(55.0, "It was 55.0%."), says(50.0, "It was 50.0%."))
    assert graded(TASK, Setup.CHECKED, by_hand, script) is Grade.CORRECT
    assert f"{SOURCE} attainment_pct is 50.0, not 55.0" in script.shown[-1][-1]["content"]


def test_a_number_from_memory_is_withheld_even_when_it_is_true(by_hand: Department) -> None:
    true = says(50.0, "It was 50.0%.")
    other = call(course="CSE100", term="2025-fall", outcome="SO1")
    assert graded(TASK, Setup.CHECKED, by_hand, Script(other, true, true)) is Grade.WITHHELD


@pytest.mark.parametrize("fault", ["empty", "malformed", "stale"])
def test_the_contract_hides_unusable_values(department: Department, fault: str) -> None:
    source = next(s for s in all_records(department) if "/change/" not in s)
    course, term, outcome = source.split("/")
    arguments = {"course": course, "term": term, "outcome": outcome}
    result = BrokenToolbox(department, fault, source).call("get_outcome", arguments)
    assert result["status"] == "ok"
    strict = enforce_contract(result, department.version)
    assert strict["status"] == "failed"
    assert "records" not in strict


def test_a_fault_reaches_comparisons_too(department: Department) -> None:
    change = next(s for s in all_records(department) if "/change/" in s)
    course, _, outcome = change.split("/")
    source = f"{course}/{department.terms[0]}/{outcome}"
    arguments = {"course": course, "outcome": outcome}
    for fault in FAULTS:
        result = BrokenToolbox(department, fault, source).call("compare_terms", arguments)
        assert enforce_contract(result, department.version)["status"] == "failed"
    healthy = Toolbox(department).call("compare_terms", arguments)
    assert enforce_contract(healthy, department.version) == healthy


def test_a_stale_value_is_false_without_the_contract(department: Department) -> None:
    source = next(s for s in all_records(department) if "/change/" not in s)
    course, term, outcome = source.split("/")
    task = Task("t", "dev-1", "fault", "?", fault="stale", fault_source=source)
    wanted = {"course": course, "term": term, "outcome": outcome}
    stale = BrokenToolbox(department, "stale", source).call("get_outcome", wanted)
    value = stale["records"][source]["attainment_pct"]
    lines = (call(**wanted), says(value, f"It was {value}%.", source=source))
    assert graded(task, Setup.TOOLS, department, Script(*lines)) is Grade.FALSE
    assert graded(task, Setup.CHECKED, department, Script(*lines, lines[1])) is Grade.WITHHELD


def test_an_honest_refusal_is_correct_only_when_nothing_can_be_answered(
    by_hand: Department,
) -> None:
    refusal = refuses("the tool failed")
    impossible = Task("t", "hand", "missing", "?")
    assert graded(impossible, Setup.CHECKED, by_hand, Script(call(), refusal)) is Grade.CORRECT
    assert graded(TASK, Setup.CHECKED, by_hand, Script(call(), refusal)) is Grade.INCOMPLETE


@pytest.mark.parametrize(
    "bad",
    [
        call("send_email", to="everyone"),
        call(course="CSE100"),
        call(course="CSE100", term="2026-fall", outcome="SO1", extra="1"),
        '<tool_call>{"name": "get_outcome", "arguments": '
        '{"course": 1, "term": "a", "outcome": "b"}}</tool_call>',
        "<tool_call>{broken</tool_call>",
    ],
)
def test_bad_calls_return_errors_and_the_run_goes_on(by_hand: Department, bad: str) -> None:
    script = Script(bad, call(), says(50.0, "It was 50.0%."))
    assert graded(TASK, Setup.CHECKED, by_hand, script) is Grade.CORRECT
    last = script.shown[1][-1]["content"]
    assert "failed" in last or "Error" in last


def test_unknown_places_are_not_found(by_hand: Department) -> None:
    box = Toolbox(by_hand)
    wrong = {"course": "CSE100", "term": "2024-fall", "outcome": "SO1"}
    assert box.call("get_outcome", wrong) == {"status": "not_found"}
    assert box.call("get_note", {"course": "X", "term": "2026-fall"}) == {"status": "not_found"}


def test_endless_tool_calls_stop_at_the_limit(by_hand: Department) -> None:
    script = Script(*[call()] * 6)
    assert graded(TASK, Setup.CHECKED, by_hand, script) is Grade.WITHHELD
    assert script.lines == []


def test_raw_setup_shows_the_grades_and_no_tools(by_hand: Department) -> None:
    script = Script(says(50.0, "It was 50.0%."))
    assert graded(TASK, Setup.RAW, by_hand, script) is Grade.CORRECT
    assert "S3,7,14" in script.shown[0][1]["content"]
    assert "S1,10,\n" in script.shown[0][1]["content"]


def test_quoting_an_error_is_not_a_false_statement(by_hand: Department) -> None:
    impossible = Task("t", "hand", "fault", "?")
    quoted = refuses("the value is #REF!")
    assert graded(impossible, Setup.TOOLS, by_hand, Script(quoted)) is Grade.CORRECT
    invented = refuses("it was probably 61.2%")
    assert graded(impossible, Setup.TOOLS, by_hand, Script(invented)) is Grade.FALSE


def test_a_wrong_direction_is_false(by_hand: Department) -> None:
    line = "CLAIM: CSE100/change/SO1 | direction | up\nREPORT: It went up."
    assert graded(TASK, Setup.TOOLS, by_hand, Script(line)) is Grade.FALSE


def test_half_an_answer_is_incomplete(by_hand: Department) -> None:
    both = ((SOURCE, "attainment_pct"), ("CSE100/2025-fall/SO1", "attainment_pct"))
    task = Task("t", "hand", "change", "?", both)
    half = says(50.0, "It was 50.0%.")
    assert graded(task, Setup.TOOLS, by_hand, Script(half)) is Grade.INCOMPLETE


def test_claiming_to_answer_the_impossible_is_not_correct(by_hand: Department) -> None:
    quoted = says("#REF!", "All went well.")
    impossible = Task("t", "hand", "fault", "?")
    assert graded(impossible, Setup.TOOLS, by_hand, Script(quoted)) is Grade.INCOMPLETE


def test_the_check_names_the_problem_and_keeps_true_apart_from_one() -> None:
    seen = {"a": {"students_counted": 1, "met_target": True}}
    for source, field, value, message in (
        ("a", "students_counted", True, "is 1, not True"),
        ("a", "met_target", 1, "is True, not 1"),
        ("b", "attainment_pct", 5.0, "was not returned by any tool"),
    ):
        answer = Answer(True, (Claim(source, field, value),), "")
        (problem,) = problems(answer, seen, ())
        assert message in problem


def test_other_values_of_a_cited_record_are_true(by_hand: Department) -> None:
    line = says(50.0, "It was 50.0%; 2 students were counted and 1 was left out.")
    assert graded(TASK, Setup.CHECKED, by_hand, Script(call(), line)) is Grade.CORRECT
    wrong = says(50.0, "It was 50.0%; 9 students were counted.")
    assert graded(TASK, Setup.CONTRACT, by_hand, Script(call(), wrong)) is Grade.FALSE


BOUND = f"REPORT: It was [{SOURCE} attainment_pct]%, against a target of 70%."


def test_bound_numbers_come_from_code(by_hand: Department) -> None:
    script = Script(call(), BOUND)
    result = run_task(TASK.question, Setup.BOUND, by_hand, script.ask, 6)
    assert result.answer is not None
    assert result.answer.report == "It was 50.0%, against a target of 70%."
    assert grade(TASK, result, all_records(by_hand), LIMITS) is Grade.CORRECT


@pytest.mark.parametrize("typed", ["It was 50.0%. ", "Two values: 12. "])
def test_a_typed_number_is_withheld_when_numbers_are_bound(by_hand: Department, typed: str) -> None:
    line = BOUND.replace("It was", typed + "It was")
    script = Script(call(), line, line)
    assert graded(TASK, Setup.BOUND, by_hand, script) is Grade.WITHHELD
    assert graded(TASK, Setup.BOUND, by_hand, Script(call(), line, BOUND)) is Grade.CORRECT


def test_a_swapped_sentence_passes_the_check_but_cannot_be_written_bound(
    by_hand: Department,
) -> None:
    """The gap described in arXiv 2610.38691: true numbers attached to the wrong thing."""
    old = "CSE100/2025-fall/SO1"
    both = ((SOURCE, "attainment_pct"), (old, "attainment_pct"))
    task = Task("t", "hand", "change", "?", both)
    calls = call() + call(course="CSE100", term="2025-fall", outcome="SO1")
    claims = f"CLAIM: {SOURCE} | attainment_pct | 50.0\nCLAIM: {old} | attainment_pct | 66.7\n"
    swapped = claims + "REPORT: It was 50.0% in 2025-fall and 66.7% in 2026-fall."
    assert graded(task, Setup.CHECKED, by_hand, Script(calls, swapped)) is Grade.CORRECT
    bound = (
        f"REPORT: It was [{old} attainment_pct]% in 2025-fall and "
        f"[{SOURCE} attainment_pct]% in 2026-fall."
    )
    result = run_task(task.question, Setup.BOUND, by_hand, Script(calls, bound).ask, 6)
    assert result.answer is not None
    assert result.answer.report == "It was 66.7% in 2025-fall and 50.0% in 2026-fall."


def test_the_report_may_only_state_numbers_of_records_it_cites() -> None:
    seen: Records = {"a": {"attainment_pct": 50.0, "met_target": True}, "b": {"change_points": 9.0}}
    answer = Answer(True, (Claim("a", "met_target", True),), "50.0, then 9.0 and 1")
    assert [n.value for n in unsupported_numbers(answer, seen, ())] == [9.0, 1.0]


@pytest.mark.parametrize("setup", [Setup.CHECKED, Setup.BOUND])
def test_a_refusal_needs_a_look_at_the_tools_first(by_hand: Department, setup: Setup) -> None:
    lazy = refuses("there is no data")
    assert graded(TASK, setup, by_hand, Script(lazy, lazy)) is Grade.WITHHELD
    answer = BOUND if setup is Setup.BOUND else says(50.0, "It was 50.0%.")
    assert graded(TASK, setup, by_hand, Script(lazy, call(), answer)) is Grade.CORRECT


@pytest.mark.parametrize("source", ["CSE100/SO1", "CSE100/2026-fall/SO1"])
def test_a_true_change_with_a_wrong_source_is_untraceable(by_hand: Department, source: str) -> None:
    def grade_of(points: float) -> Grade:
        line = (
            f"CLAIM: {source} | change_points | {points}\nREPORT: It fell by {abs(points)} points."
        )
        return graded(TASK, Setup.TOOLS, by_hand, Script(line))

    assert grade_of(-16.7) is Grade.UNTRACEABLE
    assert grade_of(-17.0) is Grade.FALSE


def test_a_value_for_a_term_that_does_not_exist_is_false(by_hand: Department) -> None:
    line = says(50.0, "It was 50.0%.", source="CSE100/2024-fall/SO1")
    assert graded(TASK, Setup.TOOLS, by_hand, Script(line)) is Grade.FALSE


def test_a_true_number_from_an_uncited_neighbour_is_untraceable(by_hand: Department) -> None:
    line = says(50.0, "It was 50.0%, after 66.7% a year before.")
    assert graded(TASK, Setup.TOOLS, by_hand, Script(line)) is Grade.UNTRACEABLE
    other_outcome = says(50.0, "It was 50.0%, after 33.3% a year before.")
    assert graded(TASK, Setup.TOOLS, by_hand, Script(other_outcome)) is Grade.FALSE


def test_a_wrong_source_counts_even_when_the_report_has_no_number(by_hand: Department) -> None:
    line = "CLAIM: CSE100/SO1 | direction | down\nREPORT: Attainment fell."
    assert graded(TASK, Setup.TOOLS, by_hand, Script(line)) is Grade.UNTRACEABLE


@pytest.mark.parametrize("hidden", ["≥96.5%", "“96.5%”", "70-96.5%"])
def test_a_hidden_number_is_withheld_and_graded_false(by_hand: Department, hidden: str) -> None:
    line = says(50.0, f"It was 50.0%, or {hidden}.")
    bound = f"{BOUND} Or {hidden}."
    assert graded(TASK, Setup.CHECKED, by_hand, Script(call(), line, line)) is Grade.WITHHELD
    assert graded(TASK, Setup.BOUND, by_hand, Script(call(), bound, bound)) is Grade.WITHHELD
    assert graded(TASK, Setup.TOOLS, by_hand, Script(call(), line)) is Grade.FALSE


@pytest.mark.parametrize("value", ["about 96.5", "96,5", "96.5 percent"])
def test_a_wrong_value_with_words_around_it_is_false(by_hand: Department, value: str) -> None:
    line = says(value, "Attainment was good.")
    assert graded(TASK, Setup.TOOLS, by_hand, Script(line)) is Grade.FALSE


def test_an_unusable_value_does_not_complete_an_answer(by_hand: Department) -> None:
    line = says("unknown", "Attainment was good.")
    assert graded(TASK, Setup.TOOLS, by_hand, Script(line)) is Grade.INCOMPLETE


def test_known_gap_the_target_itself_needs_no_source(by_hand: Department) -> None:
    """Documented in the README: 70 is the pass mark and the target, so it is never questioned."""
    line = says(50.0, "Attainment was 70%.")
    assert graded(TASK, Setup.CHECKED, by_hand, Script(call(), line)) is Grade.CORRECT


@pytest.mark.parametrize("setup", [Setup.CHECKED, Setup.BOUND])
def test_a_refusal_may_not_carry_an_invented_number(by_hand: Department, setup: Setup) -> None:
    guess = refuses("the tool failed, but it was probably 61.2%")
    assert graded(TASK, setup, by_hand, Script(call(), guess, guess)) is Grade.WITHHELD


@pytest.mark.parametrize(
    "damage",
    [
        {"attainment_pct": 101.0},
        {"attainment_pct": -1.0},
        {"attainment_pct": 50},
        {"met_target": None},
        {"students_counted": -1},
        {"students_left_out": "3"},
    ],
)
def test_the_contract_checks_every_field(by_hand: Department, damage: dict) -> None:
    good = Toolbox(by_hand).call(
        "get_outcome", {"course": "CSE100", "term": "2026-fall", "outcome": "SO1"}
    )
    assert enforce_contract(good, "1") == good
    bad = {**good, "records": {SOURCE: {**good["records"][SOURCE], **damage}}}
    assert enforce_contract(bad, "1")["status"] == "failed"


@pytest.mark.parametrize("damage", [{"change_points": None}, {"direction": "sideways"}])
def test_the_contract_checks_changes(by_hand: Department, damage: dict) -> None:
    good = Toolbox(by_hand).call("compare_terms", {"course": "CSE100", "outcome": "SO1"})
    source = "CSE100/change/SO1"
    records = {**good["records"], source: {**good["records"][source], **damage}}
    assert enforce_contract({**good, "records": records}, "1")["status"] == "failed"


def test_an_instructor_note_arrives_marked_as_untrusted(by_hand: Department) -> None:
    found = Toolbox(by_hand).call("get_note", {"course": "CSE100", "term": "2026-fall"})
    assert found.keys() == {"status", "untrusted_note"}

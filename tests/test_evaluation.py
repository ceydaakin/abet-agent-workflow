import json

from abet_agent.agents.runner import Setup
from abet_agent.demo.page import demo_cases, demo_page
from abet_agent.domain import Department, Task
from abet_agent.evaluation.experiment import (
    Case,
    applies,
    counts,
    paired_change,
    run_department,
    select,
)
from abet_agent.evaluation.grading import Grade
from abet_agent.evaluation.tasks import build_tasks
from abet_agent.ingestion.calculator import all_records


def perfect(department: Department, seed: int):
    """A stand-in model that answers only when every tool result is true."""
    # The same question can be asked with a working and with a broken tool. Both need one call.
    tasks = {task.question: task for task in reversed(build_tasks(department, seed))}
    records = all_records(department)

    def ask(messages: list[dict], tools: list[dict]) -> str:
        task = tasks[messages[1]["content"].split("Question: ")[-1]]
        if tools and messages[-1]["role"] == "user":
            sources = dict.fromkeys(source for source, _ in task.expected)
            return "\n".join(map(_call, sources)) or _call(task.fault_source or "X/2024-fall/SO2")
        results = [json.loads(m["content"]) for m in messages if m["role"] == "tool"]
        healthy = all(
            result["status"] == "ok"
            and all(record == records[source] for source, record in result["records"].items())
            for result in results
        )
        if not healthy or not task.expected:
            return "CANNOT_ANSWER: the value is not available"
        if "square brackets" in messages[0]["content"]:
            return "REPORT: See " + " and ".join(f"[{s} {field}]" for s, field in task.expected)
        claims = [f"CLAIM: {s} | {field} | {records[s][field]}" for s, field in task.expected]
        return "\n".join([*claims, "REPORT: See the values."])

    return ask


def _call(source: str) -> str:
    course, term, outcome = source.split("/")
    name = "compare_terms" if term == "change" else "get_outcome"
    arguments = {"course": course, "outcome": outcome}
    if term != "change":
        arguments["term"] = term
    return f"<tool_call>{json.dumps({'name': name, 'arguments': arguments})}</tool_call>"


def test_a_perfect_model_gets_everything_right_in_every_setup(department: Department) -> None:
    cases = run_department(department, 101, perfect(department, 101), 6)
    assert len(cases) == 15 + 4 * 19
    assert {case.grade for case in cases} == {Grade.CORRECT}
    assert len(select(cases, Setup.RAW, faulty=True)) == 0
    assert counts(select(cases, Setup.CHECKED, faulty=True))["correct"] == 4


def case(name: str, grade: Grade) -> Case:
    return Case(Task(name, "d", "lookup", "?"), Setup.TOOLS, None, grade, {})  # type: ignore[arg-type]


def test_paired_change_matches_tasks_not_positions() -> None:
    before = [case("a", Grade.FALSE), case("b", Grade.CORRECT)]
    after = [case("b", Grade.CORRECT), case("a", Grade.CORRECT)]
    change, low, high = paired_change(before, after, Grade.FALSE, 1000, 1)
    assert (change, low, high) == (-50.0, -100.0, 0.0)
    assert paired_change(before, before, Grade.FALSE, 1000, 1) == (0.0, 0.0, 0.0)
    # Each task changed, in opposite directions. Matching by position would see no change at all.
    swapped = [case("b", Grade.FALSE), case("a", Grade.CORRECT)]
    assert paired_change(before, swapped, Grade.FALSE, 1000, 1) == (0.0, -100.0, 100.0)


def test_faults_do_not_apply_without_tools() -> None:
    broken = Task("t", "d", "fault", "?", fault="empty", fault_source="a")
    assert [applies(broken, setup) for setup in Setup] == [False, True, True, True, True]


def test_the_demo_shows_every_kind_and_escapes_model_text(department: Department) -> None:
    honest = perfect(department, 101)

    def ask(messages: list[dict], tools: list[dict]) -> str:
        return honest(messages, tools).replace("See ", "<img src=x onerror=alert(1)> ")

    cases = run_department(department, 101, ask, 6)
    assert len(demo_cases(cases)) == 7
    page = demo_page(cases, "model", department.version)
    assert "<img" not in page and "&lt;img" in page
    first = next(c for c in demo_cases(cases) if c.task.family == "lookup").result.answer
    assert first is not None
    assert f'&gt; <a href="#s0-0">{first.claims[0].value}</a>' in page
    assert '<details id="s0-0">' in page
    assert "refused: this draft was already released once" in page
    assert page.count("nobody approved this exact draft") == 2

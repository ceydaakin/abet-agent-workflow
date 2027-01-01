from abet_agent.agents.runner import Result, Setup
from abet_agent.config import EvaluationConfig
from abet_agent.domain import Task
from abet_agent.evaluation.experiment import Case
from abet_agent.evaluation.grading import Grade
from abet_agent.evaluation.report import format_results, summary

GRADES = {
    Setup.RAW: [Grade.FALSE, Grade.FALSE, Grade.CORRECT, Grade.UNREADABLE],
    Setup.TOOLS: [Grade.FALSE, Grade.CORRECT, Grade.CORRECT, Grade.CORRECT],
    Setup.CONTRACT: [Grade.FALSE, Grade.CORRECT, Grade.CORRECT, Grade.CORRECT],
    Setup.CHECKED: [Grade.WITHHELD, Grade.CORRECT, Grade.CORRECT, Grade.CORRECT],
    Setup.BOUND: [Grade.CORRECT, Grade.CORRECT, Grade.CORRECT, Grade.INCOMPLETE],
}


def cases() -> list[Case]:
    found = [
        Case(Task(f"d/lookup-{i}", "d", "lookup", "?"), setup, Result(None), grade)
        for setup, grades in GRADES.items()
        for i, grade in enumerate(grades)
    ]
    broken = Task("d/fault-0", "d", "fault", "?", fault="stale", fault_source="a/b/c")
    for setup in Setup:
        if setup is not Setup.RAW:
            grade = Grade.FALSE if setup is Setup.TOOLS else Grade.CORRECT
            found.append(Case(broken, setup, Result(None), grade))
    return found


def test_every_table_puts_the_counts_under_their_own_heading() -> None:
    lines = format_results({"m": cases()}, EvaluationConfig(1000, 1)).splitlines()
    assert "**Working tools** (4 tasks)" in lines
    assert "**One broken tool result per task** (1 tasks)" in lines
    head = "| Setup | Correct | False | Untraceable | Incomplete | Unreadable | Withheld |"
    assert lines.count(head) == 2
    assert "| All grades in the prompt | 1 | 2 | 0 | 0 | 1 | 0 |" in lines
    assert "| + answer check | 3 | 0 | 0 | 0 | 0 | 1 |" in lines
    assert "| + bound numbers | 3 | 0 | 0 | 1 | 0 | 0 |" in lines
    assert "| lookup | 1 / 2 / 4 | 3 / 1 / 4 | 3 / 1 / 4 | 3 / 0 / 4 | 3 / 0 / 4 |" in lines
    assert "| fault: stale | n/a | 0 / 1 / 1 | 1 / 0 / 1 | 1 / 0 / 1 | 1 / 0 / 1 |" in lines


def test_a_step_that_removes_false_answers_is_negative() -> None:
    lines = format_results({"m": cases()}, EvaluationConfig(1000, 1)).splitlines()
    (tools,) = [line for line in lines if line.startswith("| Calculator tools | working tools |")]
    assert tools.split("|")[3].strip().startswith("-25.0 (")
    assert tools.split("|")[4].strip().startswith("+50.0 (")
    assert "| + tool contract | broken tool | -100.0 (-100.0 to -100.0) | +100.0" in "\n".join(
        lines
    )


def test_summary_counts() -> None:
    found = summary({"m": cases()})["m"]
    assert found["raw"]["false"] == 2
    assert "raw_faulty" not in found
    assert found["tools_faulty"] == {**dict.fromkeys(found["raw"], 0), "false": 1}

"""The result tables, written from graded cases."""

from collections import defaultdict

from abet_agent.agents.runner import Setup
from abet_agent.config import EvaluationConfig
from abet_agent.evaluation.experiment import Case, counts, paired_change, select
from abet_agent.evaluation.grading import Grade

LABELS = {
    Setup.RAW: "All grades in the prompt",
    Setup.TOOLS: "Calculator tools",
    Setup.CONTRACT: "+ tool contract",
    Setup.CHECKED: "+ answer check",
    Setup.BOUND: "+ bound numbers",
}
STEPS = (
    (Setup.RAW, Setup.TOOLS),
    (Setup.TOOLS, Setup.CONTRACT),
    (Setup.CONTRACT, Setup.CHECKED),
    (Setup.CHECKED, Setup.BOUND),
)


def format_results(cases_by_model: dict[str, list[Case]], config: EvaluationConfig) -> str:
    parts = ["# Results on the test departments", ""]
    for model, cases in cases_by_model.items():
        parts += [f"## {model}", ""]
        for faulty, title in ((False, "Working tools"), (True, "One broken tool result per task")):
            rows = {setup: select(cases, setup, faulty) for setup in Setup}
            parts += _table(title, {setup: row for setup, row in rows.items() if row})
        parts += _by_family(cases) + _steps(cases, config)
    return "\n".join(parts)


def summary(cases_by_model: dict[str, list[Case]]) -> dict[str, dict[str, dict[str, int]]]:
    return {
        model: {
            f"{setup.value}{'_faulty' if faulty else ''}": counts(chosen)
            for setup in Setup
            for faulty in (False, True)
            if (chosen := select(cases, setup, faulty))
        }
        for model, cases in cases_by_model.items()
    }


def _table(title: str, rows: dict[Setup, list[Case]]) -> list[str]:
    lines = [f"**{title}** ({len(next(iter(rows.values())))} tasks)", ""]
    lines.append("| Setup | " + " | ".join(grade.value.capitalize() for grade in Grade) + " |")
    lines.append("|---|" + "---|" * len(Grade))
    for setup, cases in rows.items():
        cells = " | ".join(str(number) for number in counts(cases).values())
        lines.append(f"| {LABELS[setup]} | {cells} |")
    return [*lines, ""]


def _by_family(cases: list[Case]) -> list[str]:
    table: dict[str, dict[Setup, list[Case]]] = defaultdict(lambda: defaultdict(list))
    for case in cases:
        family = case.task.family
        name = f"{family}: {case.task.fault}" if case.task.fault else family
        table[name][case.setup].append(case)
    lines = ["**Correct / false / tasks, by kind of task**", ""]
    lines.append("| Task | " + " | ".join(LABELS[setup] for setup in Setup) + " |")
    lines.append("|---|" + "---|" * len(Setup))
    for family, by_setup in table.items():
        cells = []
        for setup in Setup:
            found = counts(by_setup[setup])
            total = len(by_setup[setup])
            shown = f"{found[Grade.CORRECT]} / {found[Grade.FALSE]} / {total}"
            cells.append(shown if total else "n/a")
        lines.append(f"| {family} | " + " | ".join(cells) + " |")
    return [*lines, ""]


def _steps(cases: list[Case], config: EvaluationConfig) -> list[str]:
    lines = ["**What each step changes**, in percentage points with a 95% interval over tasks", ""]
    lines += ["| Step | Tasks | False answers | Correct answers |", "|---|---|---|---|"]
    for before, after in STEPS:
        for faulty in (False, True):
            old, new = select(cases, before, faulty), select(cases, after, faulty)
            if not old:
                continue
            shown = []
            for grade in (Grade.FALSE, Grade.CORRECT):
                change, low, high = paired_change(
                    old, new, grade, config.bootstrap_samples, config.bootstrap_seed
                )
                shown.append(f"{change:+.1f} ({low:+.1f} to {high:+.1f})")
            tasks = "broken tool" if faulty else "working tools"
            lines.append(f"| {LABELS[after]} | {tasks} | {shown[0]} | {shown[1]} |")
    return [*lines, ""]

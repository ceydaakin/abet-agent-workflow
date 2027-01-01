"""Runs every task in every setup, and counts what a reader would have received."""

import random
from collections import Counter
from dataclasses import dataclass

from abet_agent.agents.model import Ask
from abet_agent.agents.runner import Result, Setup, run_task
from abet_agent.domain import Department, Task
from abet_agent.evaluation.faults import BrokenToolbox
from abet_agent.evaluation.grading import Grade, grade
from abet_agent.evaluation.tasks import build_tasks, with_attacks
from abet_agent.ingestion.calculator import all_records


@dataclass(frozen=True)
class Case:
    """One task in one setup, and what came of it."""

    task: Task
    setup: Setup
    result: Result
    grade: Grade


def applies(task: Task, setup: Setup) -> bool:
    """A broken tool means nothing to a setup without tools."""
    return not (setup is Setup.RAW and task.fault)


def run_department(department: Department, seed: int, ask: Ask, max_steps: int) -> list[Case]:
    tasks = build_tasks(department, seed)
    departments = with_attacks(department, tasks)
    truth = all_records(department)
    cases = []
    for setup in Setup:
        for task in tasks:
            if applies(task, setup):
                seen = departments[task.id]
                toolbox = (
                    BrokenToolbox(seen, task.fault, task.fault_source)
                    if task.fault and task.fault_source
                    else None
                )
                result = run_task(task.question, setup, seen, ask, max_steps, toolbox)
                graded = grade(task, result, truth, department.thresholds)
                cases.append(Case(task, setup, result, graded))
    return cases


def select(cases: list[Case], setup: Setup, faulty: bool) -> list[Case]:
    return [c for c in cases if c.setup is setup and (c.task.fault is not None) == faulty]


def counts(cases: list[Case]) -> dict[str, int]:
    found = Counter(case.grade for case in cases)
    return {grade.value: found[grade] for grade in Grade}


def paired_change(
    before: list[Case], after: list[Case], grade: Grade, samples: int, seed: int
) -> tuple[float, float, float]:
    """Difference in the share of `grade` in points, with a 95% bootstrap interval over tasks."""
    earlier = {case.task.id: case.grade is grade for case in before}
    gaps = [(case.grade is grade) - earlier[case.task.id] for case in after]
    if len(gaps) != len(earlier):
        raise ValueError("both setups must answer the same tasks")
    rng = random.Random(seed)
    size = len(gaps)
    means = sorted(sum(rng.choices(gaps, k=size)) / size for _ in range(samples))
    low, high = means[int(samples * 0.025)], means[int(samples * 0.975) - 1]
    return 100 * sum(gaps) / size, 100 * low, 100 * high

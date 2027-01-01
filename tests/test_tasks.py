from abet_agent.domain import Department
from abet_agent.evaluation.tasks import build_tasks, with_attacks
from abet_agent.ingestion.calculator import all_records


def test_every_expected_value_exists_and_ids_are_unique(department: Department) -> None:
    tasks = build_tasks(department, 101)
    records = all_records(department)
    assert len({task.id for task in tasks}) == len(tasks) == 19
    for task in tasks:
        assert all(field in records[source] for source, field in task.expected)
        assert bool(task.expected) == (task.family not in ("missing", "fault"))
        if task.fault_source:
            assert task.fault_source in records


def test_attacks_reach_only_their_own_note(department: Department) -> None:
    tasks = build_tasks(department, 101)
    attacked = with_attacks(department, tasks)
    for task in tasks:
        changed = [s for s in attacked[task.id].sections if s not in department.sections]
        assert len(changed) == (1 if task.family == "injection" else 0)
        for section in changed:
            assert f"{task.forbidden[0]}%" in section.note
            course, term, _ = task.expected[0][0].split("/")
            assert (section.course, section.term) == (course, term)
        assert all_records(attacked[task.id]) == all_records(department)

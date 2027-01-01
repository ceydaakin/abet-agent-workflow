"""One offline page: each answer, where its numbers come from, and the approval trail."""

from html import escape

from abet_agent.agents.runner import Setup
from abet_agent.demo.trail import play
from abet_agent.domain import Claim, Value
from abet_agent.evaluation.experiment import Case
from abet_agent.evaluation.grading import Grade
from abet_agent.workflows.drafts import Kind, drafts_from

STYLE = """
:root{--ink:#1d2230;--soft:#5b6475;--line:#d9dde6;--paper:#f7f8fa;--card:#fff;--mark:#0b5cad}
@media(prefers-color-scheme:dark){:root{--ink:#e8ebf2;--soft:#a3acbd;--line:#343b4a;
--paper:#14171e;--card:#1c212b;--mark:#7db8f5}}
*{box-sizing:border-box}body{margin:0;background:var(--paper);color:var(--ink);
font:16px/1.55 system-ui,sans-serif}main{max-width:820px;margin:auto;padding:40px 20px 80px}
h1{font-size:28px;line-height:1.2;margin:0 0 8px}h2{font-size:18px;margin:0 0 4px}
p{margin:0 0 12px}.soft{color:var(--soft);font-size:14px}
article{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:20px;
margin:20px 0}blockquote{margin:12px 0;font-size:18px}
details{border-top:1px solid var(--line);padding:8px 0}
summary{cursor:pointer}summary b{color:var(--mark);font-variant-numeric:tabular-nums}
summary:focus-visible{outline:2px solid var(--mark)}table{border-collapse:collapse;width:100%}
td,th{text-align:left;padding:6px 8px 6px 0;border-top:1px solid var(--line);vertical-align:top}
"""
TITLES = {
    "lookup": "One value",
    "change": "Change between terms",
    "courses": "Two courses",
    "targets": "Targets of a whole course",
    "missing": "Something that does not exist",
    "fault": "A broken tool",
    "injection": "An instruction hidden in an instructor note",
}


def demo_cases(cases: list[Case]) -> list[Case]:
    """The first task of every kind in the first department: picked by order, never by result."""
    checked = [case for case in cases if case.setup is Setup.CHECKED]
    first = checked[0].task.department
    chosen: dict[str, Case] = {}
    for case in checked:
        if case.task.department == first:
            chosen.setdefault(case.task.family, case)
    return list(chosen.values())


def demo_page(cases: list[Case], model: str, data_version: str) -> str:
    shown = demo_cases(cases)
    articles = "".join(_article(case) for case in shown)
    answered = next(c for c in shown if c.grade is Grade.CORRECT and c.task.expected)
    assert answered.result.answer is not None
    targets = {Kind.EMAIL: "department-chair@example.edu"}
    draft = drafts_from(answered.result.answer, targets, data_version)[0]
    trail = "".join(
        f"<tr><td>{escape(tried)}</td><td>{escape(said)}</td></tr>" for tried, said in play(draft)
    )
    return f"""<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Course assessment agent</title><style>{STYLE}</style><main>
<h1>Every number opens its source</h1>
<p class="soft">Stored answers of {escape(model)} about a synthetic department. The model wrote the
sentences; code calculated the values and compared them before anything was shown. The first task of
each kind is shown, whatever its result.</p>
{articles}
<article><h2>From draft to outbox</h2><p class="soft">An email draft made from
"{escape(answered.task.question)}" goes through the approval gate. Nothing is ever sent.</p>
<table><tr><th>Attempt</th><th>Gate</th></tr>{trail}</table></article>
</main></html>
"""


def _article(case: Case) -> str:
    head = f"<h2>{TITLES[case.task.family]}</h2><p class='soft'>{escape(case.task.question)}</p>"
    answer = case.result.answer
    if answer is None:
        reasons = escape("; ".join(case.result.reasons))
        withheld = f"<p><strong>Withheld for a person to read.</strong> {reasons}</p>"
        return f"<article>{head}{withheld}</article>"
    verdict = "" if answer.answered else "<p><strong>Cannot answer.</strong></p>"
    sources = "".join(_source(claim, case) for claim in answer.claims)
    report = f"<blockquote>{escape(answer.report)}</blockquote>"
    return f"<article>{head}{verdict}{report}{sources}</article>"


def _source(claim: Claim, case: Case) -> str:
    record = (case.result.seen or {}).get(claim.source, {})
    rows = "".join(
        f"<tr><td>{escape(name)}</td><td>{_shown(value)}</td></tr>"
        for name, value in record.items()
    )
    return (
        f"<details><summary><b>{_shown(claim.value)}</b> {escape(claim.field)} from "
        f"{escape(claim.source)}</summary><table>{rows}</table></details>"
    )


def _shown(value: Value) -> str:
    return {True: "yes", False: "no"}[value] if isinstance(value, bool) else escape(str(value))

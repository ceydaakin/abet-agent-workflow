"""One offline page: each answer, where its numbers come from, and the approval trail."""

from html import escape

from abet_agent.agents.parse import shown
from abet_agent.agents.runner import Setup
from abet_agent.demo.trail import play
from abet_agent.domain import Answer, Claim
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
a{color:var(--mark);font-variant-numeric:tabular-nums}details:target{outline:2px solid var(--mark)}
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
    shown_setup = [case for case in cases if case.setup is Setup.BOUND]
    first = shown_setup[0].task.department
    chosen: dict[str, Case] = {}
    for case in shown_setup:
        if case.task.department == first:
            chosen.setdefault(case.task.family, case)
    return list(chosen.values())


def demo_page(cases: list[Case], model: str, data_version: str) -> str:
    picked = demo_cases(cases)
    articles = "".join(_article(case, i) for i, case in enumerate(picked))
    bound = (case for case in cases if case.setup is Setup.BOUND and case.task.expected)
    answered = next(case for case in bound if case.grade is Grade.CORRECT)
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
sentences and named a source for every value; code calculated the values and put them in. The first
task of each kind is shown, whatever its result.</p>
{articles}
<article><h2>From draft to outbox</h2><p class="soft">An email draft made from
"{escape(answered.task.question)}" goes through the approval gate. Nothing is ever sent.</p>
<table><tr><th>Attempt</th><th>Gate</th></tr>{trail}</table></article>
</main><script>
addEventListener("hashchange",()=>{{const d=document.querySelector(location.hash||"#none");
if(d)d.open=true}})
</script></html>
"""


def _article(case: Case, number: int) -> str:
    head = f"<h2>{TITLES[case.task.family]}</h2><p class='soft'>{escape(case.task.question)}</p>"
    answer = case.result.answer
    if answer is None:
        reasons = escape("; ".join(dict.fromkeys(case.result.reasons)))
        withheld = f"<p><strong>Withheld for a person to read.</strong> {reasons}</p>"
        return f"<article>{head}{withheld}</article>"
    verdict = "" if answer.answered else "<p><strong>Cannot answer.</strong></p>"
    sources = "".join(
        _source(claim, case, f"s{number}-{i}") for i, claim in enumerate(answer.claims)
    )
    report = f"<blockquote>{_linked(answer, number)}</blockquote>"
    return f"<article>{head}{verdict}{report}{sources}</article>"


def _linked(answer: Answer, number: int) -> str:
    """Every value that code put into the sentence links to its source."""
    if not answer.between:
        return escape(answer.report)
    links = [
        f'<a href="#s{number}-{i}">{escape(shown(claim.value))}</a>'
        for i, claim in enumerate(answer.claims)
    ]
    texts = map(escape, answer.between)
    return "".join(text + link for text, link in zip(texts, [*links, ""], strict=True))


def _source(claim: Claim, case: Case, anchor: str) -> str:
    record = (case.result.seen or {}).get(claim.source, {})
    rows = "".join(
        f"<tr><td>{escape(name)}</td><td>{escape(shown(value))}</td></tr>"
        for name, value in record.items()
    )
    return (
        f'<details id="{anchor}"><summary><b>{escape(shown(claim.value))}</b> '
        f"{escape(claim.field)} from {escape(claim.source)}</summary>"
        f"<table>{rows}</table></details>"
    )

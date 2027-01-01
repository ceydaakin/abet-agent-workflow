"""Command line: one command per stage, and the three steps of an approval."""

import argparse
import json
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path

from abet_agent.agents.model import LocalModel, ReplyStore
from abet_agent.agents.runner import Setup
from abet_agent.config import Config, load_config
from abet_agent.data.store import read_department, write_department
from abet_agent.data.synthetic import generate
from abet_agent.demo.page import demo_page
from abet_agent.domain import Department
from abet_agent.evaluation.experiment import Case, counts, run_department, select
from abet_agent.evaluation.report import format_results, summary
from abet_agent.workflows.drafts import Draft, Kind, drafts_from
from abet_agent.workflows.gate import Gate, Refused
from abet_agent.workflows.ledger import Ledger

DATA = Path("data")
STORED = Path("experiments")
OUTBOX = Path("outbox")
DEMO_MODEL = "qwen3_5-9b"
APPROVERS = frozenset({"course-coordinator"})
TARGETS = {
    Kind.REPORT: "course assessment report",
    Kind.EMAIL: "department-chair@example.edu",
    Kind.ARCHIVE: "accreditation archive",
    Kind.FORM: "course improvement form",
}


def prepare(config: Config, args: argparse.Namespace) -> None:
    for name, seed in {**config.data.dev, **config.data.test}.items():
        data = config.data
        department = generate(name, seed, data.version, data.pass_mark, data.target)
        write_department(department, seed, DATA / name)
    print(f"{len(config.data.dev) + len(config.data.test)} departments in {DATA}")


def ask(config: Config, args: argparse.Namespace) -> None:
    for name in args.model or config.models:
        model = LocalModel(config.models[name], config.agent.max_reply_tokens)
        store = ReplyStore(replies_path(args.run, name, args.split), model.ask)
        for department, seed in splits(config)[args.split].items():
            cases = run_department(
                department_of(config, department), seed, store.ask, config.agent.max_steps
            )
            done = {setup.value: counts(select(cases, setup, False)) for setup in Setup}
            shown = done if args.split == "dev" else "done"
            print(name, department, shown, f"{store.asked} new replies", flush=True)


def evaluate(config: Config, args: argparse.Namespace) -> None:
    cases = {name: stored_cases(config, args.run, name) for name in config.models}
    (args.run / "results.md").write_text(format_results(cases, config.evaluation))
    (args.run / "results.json").write_text(json.dumps(summary(cases), indent=2) + "\n")
    print(f"{args.run / 'results.md'} written")


def demo(config: Config, args: argparse.Namespace) -> None:
    cases = stored_cases(config, args.run, DEMO_MODEL)
    page = demo_page(cases, config.models[DEMO_MODEL].repo, config.data.version)
    (args.run / "demo.html").write_text(page)
    print(f"{args.run / 'demo.html'} written")


def compare(config: Config, args: argparse.Namespace) -> None:
    """Reply by reply, not only the totals."""
    different = 0
    for name in config.models:
        stored, fresh = (
            replies_path(run, name, "test").read_text().splitlines() for run in (STORED, args.run)
        )
        same = len(set(stored) & set(fresh))
        different += len(set(stored) ^ set(fresh))
        print(f"{name}: {same} of {len(stored)} stored replies are identical")
    if different:
        raise SystemExit(f"{different} replies differ")


def draft(config: Config, args: argparse.Namespace) -> None:
    cases = stored_cases(config, args.run, DEMO_MODEL)
    found = [c for c in cases if c.task.id == args.task and c.setup is Setup.BOUND]
    if not found or not found[0].result.answer or not found[0].result.answer.answered:
        raise SystemExit(f"{args.task} has no answer that could become a draft")
    for item in drafts_from(found[0].result.answer, TARGETS, config.data.version):
        gate(config).submit(item)
        path = draft_path(item.digest)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(asdict(item)))
        print(f"{item.digest[:12]}  {item.kind} to {item.target}")


def decide(config: Config, args: argparse.Namespace) -> None:
    item = read_draft(args.draft)
    print(f"{item.kind} to {item.target}\n\n{item.body}")
    answer = input("Type 'approve' or 'deny': ").strip()
    if answer not in ("approve", "deny"):
        raise SystemExit("nothing was recorded")
    gate(config).decide(item, args.by, approved=answer == "approve")


def release(config: Config, args: argparse.Namespace) -> None:
    print(f"written to {gate(config).release(read_draft(args.draft))}, not sent")


def department_of(config: Config, name: str) -> Department:
    department = read_department(DATA / name)
    if department.version != config.data.version:
        raise SystemExit(f"{name} holds data {department.version}; run `abet-agent prepare`")
    return department


def gate(config: Config) -> Gate:
    ledger = Ledger(OUTBOX / "ledger.jsonl")
    version = config.data.version
    return Gate(ledger, OUTBOX / "released", APPROVERS, version, lambda: datetime.now(UTC))


def draft_path(digest: str) -> Path:
    return OUTBOX / "drafts" / f"{digest}.json"


def read_draft(prefix: str) -> Draft:
    found = [path for path in (OUTBOX / "drafts").glob("*.json") if path.stem.startswith(prefix)]
    if len(found) != 1:
        raise SystemExit(f"{len(found)} drafts start with {prefix}")
    raw = json.loads(found[0].read_text())
    return Draft(**{**raw, "kind": Kind(raw["kind"])})


def splits(config: Config) -> dict[str, dict[str, int]]:
    return {"dev": config.data.dev, "test": config.data.test}


def replies_path(run: Path, model: str, split: str) -> Path:
    return run / "replies" / f"{model}-{split}.jsonl"


def stored_cases(config: Config, run: Path, model: str) -> list[Case]:
    store = ReplyStore(replies_path(run, model, "test"))
    return [
        case
        for name, seed in config.data.test.items()
        for case in run_department(
            department_of(config, name), seed, store.ask, config.agent.max_steps
        )
    ]


COMMANDS = {
    "prepare": prepare,
    "ask": ask,
    "evaluate": evaluate,
    "demo": demo,
    "compare": compare,
    "draft": draft,
    "decide": decide,
    "release": release,
}


def main() -> None:
    parser = argparse.ArgumentParser(prog="abet-agent", description=__doc__)
    parser.add_argument("--config", type=Path, default=Path("configs/default.toml"))
    parser.add_argument("--run", type=Path, default=STORED, help="folder of replies and results")
    commands = parser.add_subparsers(dest="command", required=True)
    parsers = {name: commands.add_parser(name) for name in COMMANDS}
    parsers["ask"].add_argument("--split", choices=("dev", "test"), default="test")
    parsers["ask"].add_argument("--model", action="append")
    parsers["draft"].add_argument("task", help="for example test-1/lookup-0")
    for name in ("decide", "release"):
        parsers[name].add_argument("draft", help="the first characters of the draft's id")
    parsers["decide"].add_argument("--by", required=True)
    args = parser.parse_args()
    try:
        COMMANDS[args.command](load_config(args.config), args)
    except Refused as reason:
        raise SystemExit(f"refused: {reason}") from None

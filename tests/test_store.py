from pathlib import Path

import pytest

from abet_agent.agents.model import ReplyStore


def test_replies_are_reused_and_a_cut_line_is_dropped(tmp_path: Path) -> None:
    path = tmp_path / "replies.jsonl"
    store = ReplyStore(path, lambda messages, tools: f"reply {len(messages)}")
    one, two = [{"role": "user", "content": "a"}], [{"role": "user", "content": "b"}] * 2
    assert (store.ask(one, []), store.ask(one, []), store.ask(two, [])) == (
        "reply 1",
        "reply 1",
        "reply 2",
    )
    assert store.asked == 2
    path.write_text(path.read_text()[:-5])
    torn = path.read_text()
    with pytest.raises(LookupError):
        ReplyStore(path).ask(two, [])
    assert path.read_text() == torn, "reading must not change the file"
    again = ReplyStore(path, lambda messages, tools: "new")
    assert (again.ask(one, []), again.ask(two, [])) == ("reply 1", "new")
    assert ReplyStore(path).ask(two, []) == "new"


def test_any_change_in_what_the_model_sees_is_a_new_question(tmp_path: Path) -> None:
    store = ReplyStore(tmp_path / "r.jsonl", lambda messages, tools: "x")
    store.ask([{"role": "user", "content": "a"}], [])
    offline = ReplyStore(tmp_path / "r.jsonl")
    for messages, tools in (
        ([{"role": "user", "content": "a "}], []),
        ([{"role": "system", "content": "a"}], []),
        ([{"role": "user", "content": "a"}], [{"name": "t"}]),
    ):
        with pytest.raises(LookupError):
            offline.ask(messages, tools)

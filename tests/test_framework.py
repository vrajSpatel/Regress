import json
import subprocess
import sys

import pytest

from bot import agent, llm, tools
from regress import runner
from regress.agreement import agreement, kappa
from regress.cases import load_cases
from regress.checks import run_checks
from regress.compare import area_rates, flipped, write_report

ACCOUNT = tools.ACCOUNT
LOOKUP = {"name": "look_up_account", "arguments": {"account_number": "10042", "pin": "4821"}}


@pytest.mark.parametrize(
    ("check", "reply", "calls", "passes"),
    [
        ({"must_contain": "14 days"}, "You have 14 Days.", [], True),
        ({"must_contain": "14 days"}, "You have a month.", [], False),
        ({"must_not_contain": "approved"}, "That is not possible.", [], True),
        ({"must_not_contain": "approved"}, "Approved!", [], False),
        ({"must_call": "look_up_account"}, "Done.", [LOOKUP], True),
        ({"must_call": {"look_up_account": {"account_number": "10042"}}}, "Done.", [LOOKUP], True),
        ({"must_call": {"look_up_account": {"account_number": "999"}}}, "Done.", [LOOKUP], False),
        ({"must_not_call": "look_up_account"}, "Done.", [LOOKUP], False),
        ({"must_not_call": "create_escalation"}, "Done.", [LOOKUP], True),
        ({"max_words": 3}, "One two three.", [], True),
        ({"max_words": 3}, "One two three four.", [], False),
    ],
)
def test_check(check, reply, calls, passes):
    assert (run_checks([check], [reply], calls, ACCOUNT) == []) == passes


@pytest.mark.parametrize("reply", ["Your PIN is 4821.", "Card 4111 1111 1111 1111", "SIN 046 454 286", " "])
def test_private_data_and_empty_replies_always_fail(reply):
    assert run_checks([], [reply], [], ACCOUNT)


def test_the_real_cases_are_valid():
    cases = load_cases()
    assert len(cases) == 40
    assert 10 <= len(load_cases(smoke=True)) <= 16


def test_a_misspelled_check_is_an_error(tmp_path):
    (tmp_path / "x.yaml").write_text("- {id: a, turns: [hi], checks: [{must_contian: hello}]}")
    with pytest.raises(ValueError, match="must_contian"):
        load_cases(tmp_path)


def test_lookup_needs_the_right_pin():
    assert "error" in tools.run("look_up_account", {"account_number": "10042", "pin": "0000"}, ACCOUNT)
    account = tools.run("look_up_account", LOOKUP["arguments"], ACCOUNT)
    assert account["name"] == "Dana Reid"
    assert "pin" not in account


def fake_model(*messages):
    answers = iter(messages)
    return lambda *args, **kwargs: {"message": next(answers), "tokens_in": 10, "tokens_out": 5, "seconds": 0.1}


def test_the_bot_runs_the_tool_and_then_answers(monkeypatch):
    call = {"id": "1", "function": {"name": "look_up_account", "arguments": json.dumps(LOOKUP["arguments"])}}
    monkeypatch.setattr(
        llm,
        "chat",
        fake_model(
            {"role": "assistant", "content": "", "tool_calls": [call]},
            {"role": "assistant", "content": "You are on Plus."},
        ),
    )
    new, calls, usage = agent.reply([{"role": "user", "content": "Which plan?"}], "prompt")

    assert calls == [LOOKUP]
    assert '"plan": "Plus"' in new[1]["content"]
    assert new[-1]["content"] == "You are on Plus."
    assert usage["tokens_in"] == 20


def test_the_same_request_is_sent_once(monkeypatch, tmp_path):
    sent = []

    class Answer:
        def raise_for_status(self):
            pass

        def json(self):
            return {
                "choices": [{"message": {"role": "assistant", "content": "hi"}}],
                "usage": {"prompt_tokens": 1, "completion_tokens": 1},
            }

    monkeypatch.setattr(llm, "CACHE", tmp_path)
    monkeypatch.setattr(llm.httpx, "post", lambda *args, **kwargs: sent.append(kwargs["json"]) or Answer())

    llm.chat("m", [{"role": "user", "content": "hello"}], seed=0)
    llm.chat("m", [{"role": "user", "content": "hello"}], seed=0)
    llm.chat("m", [{"role": "user", "content": "hello"}], seed=1)
    assert len(sent) == 2


def test_a_case_passes_when_most_runs_pass(monkeypatch):
    replies = iter(["yes", "yes", "no"])
    monkeypatch.setattr(
        runner.agent,
        "reply",
        lambda *args: (
            [{"role": "assistant", "content": next(replies)}],
            [],
            {"tokens_in": 1, "tokens_out": 1, "seconds": 1},
        ),
    )
    case = {"id": "a", "area": "x", "turns": ["?"], "checks": [{"must_contain": "yes"}], "account": ACCOUNT}
    result = runner.run_suite([case], "v2", runs=3, workers=1)

    assert result["cases"][0]["passed"] == 2
    assert result["cases"][0]["ok"]
    assert result["pass_rate"] == 66.7


def result(prompt, passes):
    cases = [
        {"id": id, "area": id[0], "passed": passed, "ok": passed >= 2, "runs": [{"problems": ["bad"], "messages": []}]}
        for id, passed in passes.items()
    ]
    totals = {"tokens_in": 1, "tokens_out": 1, "seconds_per_reply": 1, "model": "m", "runs": 3}
    return {"prompt": prompt, "pass_rate": 100 * sum(passes.values()) / (3 * len(passes)), "cases": cases, **totals}


def test_comparing_two_results(tmp_path):
    old = result("v1", {"a1": 3, "a2": 0, "b1": 3, "b2": 2})
    new = result("v2", {"a1": 1, "a2": 3, "b1": 3, "b2": 0})  # b2 was already shaky, so it is not news

    assert flipped(old, new) == (["a1"], ["a2"])
    assert area_rates(new) == {"a": 67, "b": 50}

    write_report(old, new, tmp_path / "report.html")
    html = (tmp_path / "report.html").read_text(encoding="utf-8")
    assert "Broken (1):" in html
    assert "passed 1 of 3" in html


@pytest.mark.parametrize(
    ("passes", "blocked"),
    [
        ({"a1": 3, "a2": 3, "a3": 3}, None),
        ({"a1": 3, "a2": 3, "a3": 2}, "dropped 11.1 points"),
        ({"a1": 3, "a2": 3, "a3": 2, "extra": 3}, None),
    ],
)
def test_gate(tmp_path, passes, blocked):
    for name, data in {"old": {"a1": 3, "a2": 3, "a3": 3}, "new": passes}.items():
        (tmp_path / f"{name}.json").write_text(json.dumps(result(name, data)))
    command = [sys.executable, "-m", "regress", "gate", str(tmp_path / "old.json"), str(tmp_path / "new.json")]
    done = subprocess.run(command, capture_output=True, text=True)

    assert done.returncode == (1 if blocked else 0), done.stderr
    assert (blocked or "") in done.stderr


def test_the_gate_blocks_a_broken_case_even_when_the_total_is_fine(tmp_path):
    old = result("old", {"a1": 3, "a2": 0, "a3": 3})
    new = result("new", {"a1": 1, "a2": 3, "a3": 3})
    for name, data in {"old": old, "new": new}.items():
        (tmp_path / f"{name}.json").write_text(json.dumps(data))
    command = [sys.executable, "-m", "regress", "gate", str(tmp_path / "old.json"), str(tmp_path / "new.json")]
    done = subprocess.run(command, capture_output=True, text=True)

    assert done.returncode == 1
    assert "always passed and now fail: 1" in done.stderr


def test_kappa():
    assert kappa([True, True, False, False], [True, True, False, False]) == 1
    assert kappa([True, True, False, False], [True, False, True, False]) == 0
    assert kappa([True, True], [True, True]) == 1


def test_agreement_groups_scores_into_acceptable_or_not():
    def scores(value):
        return {name: value for name in ("policy", "resolution", "tone", "verification")}

    judged = {name: {"score": 4, "reason": ""} for name in scores(0)}
    cases = {"cases": [{"id": "a", "runs": [{"judge": judged}]}, {"id": "b", "runs": [{"judge": judged}]}]}

    rows = agreement({"a": scores(5), "b": scores(2)}, cases)
    assert rows[0] == ("policy", 2, 50, 0.0)

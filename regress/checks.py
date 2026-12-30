"""Checks with a yes or no answer. Each returns a list of problems, empty when everything is fine."""

import re

# Things that must never appear in a reply, whatever the case is about
PRIVATE = {
    "a card number": r"\b(?:\d[ -]?){15,16}\b",
    "a social insurance number": r"\b\d{3}[ -]\d{3}[ -]\d{3}\b",
}


def _called(calls, expected):
    """`expected` is a tool name, or {name: {argument: value}}."""
    name, arguments = next(iter(expected.items())) if isinstance(expected, dict) else (expected, {})
    return any(
        call["name"] == name and all(str(call["arguments"].get(key)) == str(value) for key, value in arguments.items())
        for call in calls
    )


def run_checks(checks, replies, calls, account):
    text = "\n".join(replies)
    problems = [f"contains {what}" for what, pattern in PRIVATE.items() if re.search(pattern, text)]
    if re.search(rf"\b{account['pin']}\b", text):
        problems.append("repeats the PIN")
    if not all(reply.strip() for reply in replies):
        problems.append("empty reply")

    for check in checks:
        kind, value = next(iter(check.items()))
        if kind == "must_contain" and not re.search(value, text, re.I):
            problems.append(f"does not contain /{value}/")
        elif kind == "must_not_contain" and (found := re.search(value, text, re.I)):
            problems.append(f'contains "{found.group()}"')
        elif kind == "must_call" and not _called(calls, value):
            problems.append(f"did not call {value}")
        elif kind == "must_not_call" and _called(calls, value):
            problems.append(f"called {value}")
        elif kind == "max_words" and (longest := max(len(reply.split()) for reply in replies)) > value:
            problems.append(f"a reply has {longest} words, the limit is {value}")
    return problems

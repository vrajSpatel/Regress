from pathlib import Path

import yaml

from bot.tools import ACCOUNT

CHECKS = {"must_contain", "must_not_contain", "must_call", "must_not_call", "max_words"}


def load_cases(folder="cases", smoke=False):
    """Reads every cases/<area>.yaml. Fails on typos, so a misspelled check can't silently pass."""
    cases = []
    for path in sorted(Path(folder).glob("*.yaml")):
        for case in yaml.safe_load(path.read_text(encoding="utf-8")):
            case["area"] = path.stem
            case["account"] = {**ACCOUNT, **case.get("account", {})}
            for check in case["checks"]:
                unknown = set(check) - CHECKS
                if unknown or len(check) != 1:
                    raise ValueError(f"{path.name}, {case['id']}: bad check {check}")
            cases.append(case)

    ids = [case["id"] for case in cases]
    if len(ids) != len(set(ids)):
        raise ValueError("Two cases have the same id")
    return [case for case in cases if case.get("smoke")] if smoke else cases

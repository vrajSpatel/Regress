"""How often the judge and a person agree, per criterion."""

from regress.judge import CRITERIA


def kappa(a, b):
    """Cohen's kappa: agreement beyond what two people would reach by luck. 1 is perfect, 0 is luck."""
    n = len(a)
    observed = sum(x == y for x, y in zip(a, b, strict=True)) / n
    expected = sum((a.count(label) / n) * (b.count(label) / n) for label in set(a) | set(b))
    return 1.0 if expected == 1 else (observed - expected) / (1 - expected)


def agreement(human, result):
    """`human` is {case id: {criterion: score}}. Scores of 4 and 5 count as acceptable, 1 to 3 as not."""
    judged = {case["id"]: case["runs"][0]["judge"] for case in result["cases"] if case["id"] in human}
    rows = []
    for name in CRITERIA:
        mine = [human[id][name] >= 4 for id in judged]
        judges = [judged[id][name]["score"] >= 4 for id in judged]
        same = 100 * sum(x == y for x, y in zip(mine, judges, strict=True)) / len(mine)
        rows.append((name, len(mine), round(same), round(kappa(mine, judges), 2)))
    return rows

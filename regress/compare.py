from pathlib import Path

from jinja2 import Environment, FileSystemLoader

from regress.judge import transcript
from regress.runner import cost


def area_rates(result):
    """Pass rate per area, in percent."""
    areas = {}
    for case in result["cases"]:
        passed, total = areas.get(case["area"], (0, 0))
        areas[case["area"]] = (passed + case["passed"], total + result["runs"])
    return {area: round(100 * passed / total) for area, (passed, total) in areas.items()}


def flipped(old, new):
    """Case ids that broke, and case ids that got fixed.

    Broken means it passed every run before and fails most runs now. A case that already
    failed now and then flips by chance, so it says nothing about the change.
    """
    before = {case["id"]: case for case in old["cases"]}
    known = [case for case in new["cases"] if case["id"] in before]
    broken = [c["id"] for c in known if before[c["id"]]["passed"] == old["runs"] and not c["ok"]]
    fixed = [c["id"] for c in known if before[c["id"]]["passed"] == 0 and c["ok"]]
    return broken, fixed


def write_report(old, new, path):
    broken, fixed = flipped(old, new)
    env = Environment(loader=FileSystemLoader(Path(__file__).parent), autoescape=True)
    html = env.get_template("report.html").render(
        old=old,
        new=new,
        old_areas=area_rates(old),
        new_areas=area_rates(new),
        broken=broken,
        fixed=fixed,
        failing=[case for case in new["cases"] if case["passed"] < new["runs"]],
        cost=cost,
        transcript=transcript,
    )
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(html, encoding="utf-8")

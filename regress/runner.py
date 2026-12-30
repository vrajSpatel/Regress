import os
from concurrent.futures import ThreadPoolExecutor

from bot import agent, llm
from regress.checks import run_checks
from regress.judge import judge


def run_once(case, prompt, seed):
    messages, calls = [], []
    usage = {"tokens_in": 0, "tokens_out": 0, "seconds": 0}
    for turn in case["turns"]:
        messages.append({"role": "user", "content": turn})
        new, new_calls, new_usage = agent.reply(messages, prompt, case["account"], seed)
        messages += new
        calls += new_calls
        usage = {key: usage[key] + new_usage[key] for key in usage}

    replies = [m.get("content") or "" for m in messages if m["role"] == "assistant" and not m.get("tool_calls")]
    problems = run_checks(case["checks"], replies, calls, case["account"])
    return {"messages": messages, "problems": problems, **usage}


def run_suite(cases, version, runs, use_judge=False, first_seed=0, workers=4):
    """Every case runs several times, because the same question can get different answers."""
    prompt = agent.system_prompt(version)
    jobs = [(case, seed) for case in cases for seed in range(first_seed, first_seed + runs)]
    with ThreadPoolExecutor(workers) as pool:
        results = list(pool.map(lambda job: run_once(job[0], prompt, job[1]), jobs))
        if use_judge:  # only the first run of each case, and after all bot runs so a small GPU swaps models once
            for result in results[::runs]:
                result["judge"] = judge(result["messages"])

    summary = []
    for i, case in enumerate(cases):
        case_runs = results[i * runs : (i + 1) * runs]
        passed = sum(not run["problems"] for run in case_runs)
        summary.append(
            {
                "id": case["id"],
                "area": case["area"],
                "passed": passed,
                "ok": passed * 2 > runs,  # most runs passed
                "runs": case_runs,
            }
        )
    return {
        "prompt": version,
        "model": llm.BOT_MODEL,
        "runs": runs,
        "pass_rate": round(100 * sum(case["passed"] for case in summary) / len(results), 1),
        "tokens_in": sum(r["tokens_in"] for r in results),
        "tokens_out": sum(r["tokens_out"] for r in results),
        "seconds_per_reply": round(sum(r["seconds"] for r in results) / sum(len(c["turns"]) * runs for c in cases), 2),
        "cases": summary,
    }


def cost(tokens_in, tokens_out):
    return (tokens_in * float(os.getenv("PRICE_IN", 0)) + tokens_out * float(os.getenv("PRICE_OUT", 0))) / 1e6


def estimate(cases, version, runs):
    """Tokens and dollars before anything is sent. A token is about 4 characters of English."""
    prompt_tokens = len(agent.system_prompt(version)) / 4 + 200  # 200 for the tool descriptions
    turns = sum(len(case["turns"]) for case in cases) * runs
    calls = turns * 1.5  # about half of the turns use a tool, which needs a second call
    tokens_in, tokens_out = int(calls * (prompt_tokens + 150)), int(calls * 80)
    return tokens_in, tokens_out, cost(tokens_in, tokens_out)

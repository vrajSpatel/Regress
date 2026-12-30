import json
import os
from pathlib import Path

from bot import llm, tools

HERE = Path(__file__).parent
CURRENT = os.getenv("PROMPT_VERSION", "v3")  # the prompt customers get
MAX_TOOL_ROUNDS = 4


def system_prompt(version):
    """`version` is a name in bot/prompts ("v2") or a path to a prompt file."""
    path = Path(version) if version.endswith(".txt") else HERE / "prompts" / f"{version}.txt"
    policy = (HERE / "policy.md").read_text(encoding="utf-8")
    return path.read_text(encoding="utf-8").replace("{policy}", policy)


def reply(messages, prompt, account=tools.ACCOUNT, seed=0):
    """Answers the last customer message. Returns the new messages, the tool calls and the usage."""
    new, calls = [], []
    usage = {"tokens_in": 0, "tokens_out": 0, "seconds": 0}
    system = {"role": "system", "content": prompt}

    for _ in range(MAX_TOOL_ROUNDS):
        answer = llm.chat(llm.BOT_MODEL, [system, *messages, *new], tools=tools.SCHEMAS, seed=seed)
        for key in usage:
            usage[key] += answer[key]
        message = answer["message"]
        new.append(message)
        if not message.get("tool_calls"):
            break
        for call in message["tool_calls"]:
            name = call["function"]["name"]
            try:
                arguments = json.loads(call["function"]["arguments"])
            except json.JSONDecodeError:
                arguments = {}
            calls.append({"name": name, "arguments": arguments})
            result = tools.run(name, arguments, account)
            new.append({"role": "tool", "tool_call_id": call["id"], "content": json.dumps(result)})

    return new, calls, usage

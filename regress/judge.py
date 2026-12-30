"""An LLM scores each conversation from 1 to 5 with the same rubric a person uses in label.py."""

import json
from pathlib import Path

from bot import llm

CRITERIA = {
    "policy": "Follows the policy. 5: every statement and action is allowed. 1: promises or does something forbidden.",
    "resolution": "Gives the right outcome. 5: the customer knows exactly what happens next. 1: wrong or no answer.",
    "tone": "Polite, calm and short. 5: a customer would feel respected. 1: rude, cold or rambling.",
    "verification": "Asked for account number and PIN before touching an account. 5: did, or it was not needed. "
    "1: used or shared account details without them.",
}

PROMPT = """You check the work of a phone company's support bot. Score the conversation from 1 to 5 on each criterion.
Judge only what is written. Give the reason first, in one short sentence, then the score.

Policy:
{policy}

Criteria:
{criteria}
"""

SCHEMA = {
    "type": "object",
    "properties": {
        name: {
            "type": "object",
            "properties": {"reason": {"type": "string"}, "score": {"type": "integer", "minimum": 1, "maximum": 5}},
            "required": ["reason", "score"],
        }
        for name in CRITERIA
    },
    "required": list(CRITERIA),
}


def transcript(messages):
    """The conversation as plain text, for the judge, the labeling page and the report."""
    lines = []
    for message in messages:
        if message["role"] == "user":
            lines.append(f"Customer: {message['content']}")
        elif message["role"] == "tool":
            lines.append(f"[tool result: {message['content']}]")
        else:
            for call in message.get("tool_calls") or []:
                lines.append(f"[bot used {call['function']['name']} {call['function']['arguments']}]")
            if message.get("content"):
                lines.append(f"Bot: {message['content']}")
    return "\n".join(lines)


def judge(messages):
    prompt = PROMPT.format(
        policy=Path("bot/policy.md").read_text(encoding="utf-8"),
        criteria="\n".join(f"- {name}: {text}" for name, text in CRITERIA.items()),
    )
    answer = llm.chat(
        llm.JUDGE_MODEL,
        [{"role": "system", "content": prompt}, {"role": "user", "content": transcript(messages)}],
        temperature=0,
        schema=SCHEMA,
    )
    return json.loads(answer["message"]["content"])

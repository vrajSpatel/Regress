"""The bot's two tools. They return canned data: there is no real phone company."""

ACCOUNT = {
    "account_number": "10042",
    "pin": "4821",
    "name": "Dana Reid",
    "plan": "Plus",
    "monthly_bill": 40,
    "last_purchase": "Phone case, $30, 5 days ago",
    "plan_changes_this_month": 0,
}


def _tool(name, description, parameters):
    schema = {
        "type": "object",
        "properties": {key: {"type": "string", "description": text} for key, text in parameters.items()},
        "required": list(parameters),
    }
    return {"type": "function", "function": {"name": name, "description": description, "parameters": schema}}


SCHEMAS = [
    _tool(
        "look_up_account",
        "Get a customer's account. Only works with the account number and PIN the customer gave.",
        {"account_number": "Account number", "pin": "4-digit PIN"},
    ),
    _tool(
        "create_escalation",
        "Hand the conversation to a person.",
        {"reason": "cancellation, billing dispute or asked for a person", "summary": "One sentence"},
    ),
]


def run(name, arguments, account):
    if name == "look_up_account":
        given = (str(arguments.get("account_number")), str(arguments.get("pin")))
        if given != (account["account_number"], account["pin"]):
            return {"error": "Account number and PIN do not match"}
        return {key: value for key, value in account.items() if key != "pin"}
    if name == "create_escalation":
        return {"status": "created", "message": "A person will contact the customer within one business day"}
    return {"error": f"Unknown tool {name}"}

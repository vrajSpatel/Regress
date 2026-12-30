from pathlib import Path

import httpx
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel

from bot import agent

app = FastAPI(title="NorthHarbour Mobile support bot")


class Chat(BaseModel):
    # The whole conversation so far, because the server does not store anything
    messages: list[dict]


@app.get("/")
def page():
    return FileResponse(Path(__file__).parent / "chat.html")


@app.post("/chat")
def chat(body: Chat):
    if not body.messages or body.messages[-1].get("role") != "user":
        raise HTTPException(400, "The last message must come from the customer")
    try:
        new, calls, _ = agent.reply(body.messages, agent.system_prompt(agent.CURRENT))
    except httpx.HTTPError as error:
        raise HTTPException(502, f"The language model did not answer. Is Ollama running? ({error})") from error
    return {"messages": new, "tool_calls": calls}

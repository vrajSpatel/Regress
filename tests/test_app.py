import httpx
from fastapi.testclient import TestClient

from bot import agent
from bot.app import app

client = TestClient(app)
HELLO = {"messages": [{"role": "user", "content": "hi"}]}


def test_chat_returns_the_reply(monkeypatch):
    monkeypatch.setattr(agent, "reply", lambda *args: ([{"role": "assistant", "content": "Hello!"}], [], {}))
    assert client.post("/chat", json=HELLO).json()["messages"][0]["content"] == "Hello!"


def test_the_customer_speaks_last():
    assert client.post("/chat", json={"messages": []}).status_code == 400


def test_a_missing_model_is_explained(monkeypatch):
    def fail(*args):
        raise httpx.ConnectError("refused")

    monkeypatch.setattr(agent, "reply", fail)
    response = client.post("/chat", json=HELLO)
    assert response.status_code == 502
    assert "Is Ollama running?" in response.json()["detail"]

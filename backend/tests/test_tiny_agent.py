"""Tests for LangGraph lesson 1. A fake AI, so it is free and offline."""
from langchain_core.messages import AIMessage, HumanMessage

from scripts.tiny_agent import build_agent, get_price


class FakeModel:
    """Gives back prepared replies and remembers what it was sent."""

    def __init__(self, *replies):
        self.replies = list(replies)
        self.seen = []

    def bind_tools(self, tools):
        return self

    def invoke(self, messages):
        self.seen.append(messages)
        return self.replies.pop(0)


def test_tool_gives_the_exact_price():
    assert get_price.invoke({"item_name": " Nasi Lemak "}) == "RM 8.50"


def test_tool_never_invents_a_price():
    assert get_price.invoke({"item_name": "pizza"}) == "This item is not on the menu."


def test_agent_uses_the_tool_then_answers():
    wants_tool = AIMessage(
        content="", tool_calls=[{"name": "get_price", "args": {"item_name": "nasi lemak"}, "id": "call-1"}]
    )
    model = FakeModel(wants_tool, AIMessage(content="It is RM 8.50."))
    result = build_agent(model).invoke({"messages": [HumanMessage("How much is nasi lemak?")]})
    assert [m.type for m in result["messages"]] == ["human", "ai", "tool", "ai"]
    assert model.seen[1][-1].content == "RM 8.50"


def test_agent_skips_the_tool_when_not_needed():
    result = build_agent(FakeModel(AIMessage(content="You are welcome."))).invoke({"messages": [HumanMessage("Thanks")]})
    assert [m.type for m in result["messages"]] == ["human", "ai"]

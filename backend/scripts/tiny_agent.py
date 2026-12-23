"""LangGraph lesson 1: a tiny agent with ONE tool."""
import sys

from langchain_core.messages import HumanMessage, SystemMessage
from langchain_core.tools import tool
from langchain_google_genai import ChatGoogleGenerativeAI
from langgraph.graph import START, MessagesState, StateGraph
from langgraph.prebuilt import ToolNode, tools_condition

from app.config import settings

# A pretend menu, prices in SEN
MENU = {"nasi lemak": 850, "teh tarik": 300}

RULES = "You help customers of a small shop. Always use the get_price tool for prices. Never guess a price."


# 1. THE TOOL: the AI reads the name and docstring to know when to use it
@tool
def get_price(item_name: str) -> str:
    """Get the price of one menu item."""
    price_sen = MENU.get(item_name.strip().lower())
    if price_sen is None:
        return "This item is not on the menu."
    return f"RM {price_sen // 100}.{price_sen % 100:02d}"


# 2. THE GRAPH: nodes (workers) and edges (arrows)
def build_agent(model):
    model_with_tools = model.bind_tools([get_price])

    def call_model(state: MessagesState) -> dict:
        reply = model_with_tools.invoke([SystemMessage(RULES), *state["messages"]])
        return {"messages": [reply]}  # added to the notebook

    graph = StateGraph(MessagesState)
    graph.add_node("model", call_model)
    graph.add_node("tools", ToolNode([get_price]))
    graph.add_edge(START, "model")
    graph.add_conditional_edges("model", tools_condition)  # tool? -> tools, if not -> END
    graph.add_edge("tools", "model")
    return graph.compile()


# 3. RUN IT
def main() -> None:
    question = sys.argv[1] if len(sys.argv) > 1 else "How much is nasi lemak?"
    model = ChatGoogleGenerativeAI(
        model=settings.chat_model, google_api_key=settings.gemini_api_key, timeout=30, max_retries=2
    )
    agent = build_agent(model)
    # recursion_limit: the agent can never loop forever
    result = agent.invoke({"messages": [HumanMessage(question)]}, {"recursion_limit": 8})
    for message in result["messages"]:
        message.pretty_print()


if __name__ == "__main__":
    main()

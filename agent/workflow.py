"""Run a bounded decide → tool → decide loop, then return the reply."""

import json
import logging
from typing import TypedDict

from langgraph.graph import END, START, StateGraph
from pydantic import ValidationError

from agent.controller import choose
from agent.guard import check_input, check_output, note_for
from tools.registry import TOOLS

MAX_DECISIONS = 4
logger = logging.getLogger(__name__)


class State(TypedDict):
    query: str
    history: list[dict]
    observations: list[dict]
    decision: dict
    steps: int
    answer: str
    flags: list


def guard_in(state):
    """Before the model: refuse override attempts without spending a model call."""
    verdict = check_input(state["query"])
    if verdict:
        return {"answer": verdict["reply"], "flags": state["flags"] + ["blocked"]}
    return {}


def route_after_guard(state):
    return "blocked" if "blocked" in state["flags"] else "decide"


def check_out(state):
    """After the model: flag peso amounts that no tool result, user message, or history supports."""
    unsupported = check_output(state["answer"], state["query"], state["history"], state["observations"])
    if unsupported:
        logger.warning("Unsupported amounts in reply: %s", unsupported)
        return {"answer": state["answer"] + note_for(unsupported), "flags": state["flags"] + ["unverified_price"]}
    return {}


def decide(state):
    if state["steps"] >= MAX_DECISIONS:
        return {"answer": "I reached my step limit. Try asking for one thing at a time."}
    try:
        decision = choose(state)
    except Exception as error:
        # Log the error type only. Provider exception text can contain sensitive data.
        logger.exception("Model request failed")
        return {"answer": "The model could not respond. Try again shortly or check the server settings."}
    return {"decision": decision, "answer": decision.get("answer", ""), "steps": state["steps"] + 1}


def execute_tool(state):
    decision = state["decision"]
    name = decision["tool"]
    tool = TOOLS.get(name)
    if tool is None:
        result = {"status": "error", "detail": "This tool is not available."}
    else:
        try:
            args = tool.inputs.model_validate(decision["args"])
            result = tool.run(**args.model_dump())
            # Tools return slim records only (menu, stall, category, price), capped by their input limits.
            if len(json.dumps(result, ensure_ascii=False)) > 4000:
                result = {"status": "error", "detail": "The tool result is too large. Narrow the request."}
        except ValidationError:
            result = {"status": "error", "detail": "Tool inputs are missing or invalid."}
        except Exception as error:
            logger.warning("Tool %s failed (%s)", name, type(error).__name__)
            result = {"status": "error", "detail": "The tool failed. Try a different request."}
    return {"observations": state["observations"] + [{"tool": name, "result": result}]}


def next_step(state):
    # Route: a decision with an answer finishes (after the output check); otherwise run the chosen tool.
    # Every path ends: guard_in can stop the turn, and MAX_DECISIONS bounds the tool loop.
    return "finish" if state["answer"] else "tool"


builder = StateGraph(State)
builder.add_node("guard_in", guard_in)
builder.add_node("decide", decide)
builder.add_node("tool", execute_tool)
builder.add_node("check_out", check_out)
builder.add_edge(START, "guard_in")
builder.add_conditional_edges("guard_in", route_after_guard, {"blocked": END, "decide": "decide"})
builder.add_conditional_edges("decide", next_step, {"finish": "check_out", "tool": "tool"})
builder.add_edge("tool", "decide")
builder.add_edge("check_out", END)
graph = builder.compile()


def reply(query, history):
    result = graph.invoke({
        "query": query,
        "history": history,
        "observations": [],
        "decision": {},
        "steps": 0,
        "answer": "",
        "flags": [],
    })
    return {
        "answer": result["answer"][:4000],
        "tools": [item["tool"] for item in result["observations"]],
        "flags": result["flags"],
    }

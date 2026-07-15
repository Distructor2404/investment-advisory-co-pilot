import logging
from typing import Literal

from langchain_anthropic import ChatAnthropic
from langchain_core.messages import AIMessage, SystemMessage
from langchain_openai import AzureChatOpenAI
from langgraph.graph import END, START, StateGraph, MessagesState
from langgraph.prebuilt import create_react_agent
from pydantic import BaseModel, Field

from config import settings
from agents.portfolio import PORTFOLIO_TOOLS
from agents.market import MARKET_TOOLS
from agents.securities import SECURITIES_TOOLS
from agents.risk import RISK_TOOLS
from agents.performance import PERFORMANCE_TOOLS
from agents.prompts import (
    PORTFOLIO_AGENT_PROMPT,
    MARKET_AGENT_PROMPT,
    SECURITIES_AGENT_PROMPT,
    RISK_AGENT_PROMPT,
    PERFORMANCE_AGENT_PROMPT,
    SUPERVISOR_PROMPT,
    SYNTHESIS_PROMPT,
)

logger = logging.getLogger("app.graph")

SPECIALISTS = ("portfolio", "market", "securities", "risk", "performance")
MAX_SPECIALIST_STEPS = 5


def build_primary_llm(streaming: bool = True) -> AzureChatOpenAI:
    """Primary LLM — Azure OpenAI (GPT-4.1)."""
    return AzureChatOpenAI(
        azure_deployment=settings.AZURE_OPENAI_DEPLOYMENT,
        azure_endpoint=settings.AZURE_OPENAI_ENDPOINT,
        api_key=settings.AZURE_OPENAI_API_KEY,
        api_version=settings.AZURE_OPENAI_VERSION,
        temperature=0,
        streaming=streaming,
        max_retries=1,
    )


def build_fallback_llm(streaming: bool = True) -> ChatAnthropic | None:
    """Fallback LLM — Anthropic Claude Sonnet 4.6. Returns None if not configured."""
    if not settings.ANTHROPIC_API_KEY:
        return None
    return ChatAnthropic(
        model=settings.ANTHROPIC_MODEL,
        api_key=settings.ANTHROPIC_API_KEY,
        temperature=0,
        streaming=streaming,
        max_tokens=4096,
    )


def build_llm(streaming: bool = True):
    """Primary LLM with the Anthropic fallback attached (for direct .invoke/.stream call sites).

    NOTE: the returned object may be a RunnableWithFallbacks and therefore is NOT suitable for
    `create_react_agent` (which needs `.bind_tools`). Specialist agents use node-level fallback instead.
    """
    primary = build_primary_llm(streaming)
    fallback = build_fallback_llm(streaming)
    return primary.with_fallbacks([fallback]) if fallback else primary


class AgentState(MessagesState):
    client_id: str
    next: str


class RouteDecision(BaseModel):
    """The supervisor's routing decision."""

    next: Literal["portfolio", "market", "securities", "risk", "performance", "FINISH"] = Field(
        description="The next specialist to invoke, or FINISH when enough info is gathered."
    )
    reason: str = Field(description="One short sentence explaining the routing choice.")


_SPEC_CONFIG = {
    "portfolio": (PORTFOLIO_TOOLS, PORTFOLIO_AGENT_PROMPT),
    "market": (MARKET_TOOLS, MARKET_AGENT_PROMPT),
    "securities": (SECURITIES_TOOLS, SECURITIES_AGENT_PROMPT),
    "risk": (RISK_TOOLS, RISK_AGENT_PROMPT),
    "performance": (PERFORMANCE_TOOLS, PERFORMANCE_AGENT_PROMPT),
}


def _make_specialist_node(name: str, primary_agent, fallback_agent, prompt_template: str):
    def node(state: AgentState) -> dict:
        client_id = state["client_id"]
        sys = SystemMessage(content=prompt_template.format(client_id=client_id))
        # Give the specialist the full conversation (question + prior specialist findings).
        convo = [m for m in state["messages"] if not isinstance(m, SystemMessage)]
        payload = {"messages": [sys, *convo]}

        try:
            result = primary_agent.invoke(payload)
        except Exception as e:
            if fallback_agent is None:
                raise
            logger.warning(
                "agent.primary_failed",
                extra={"event": "graph", "agent": name, "error": str(e), "fallback": "anthropic"},
            )
            result = fallback_agent.invoke(payload)

        final = result["messages"][-1]
        content = final.content if isinstance(final.content, str) else str(final.content)
        logger.info("agent.responded", extra={"event": "graph", "agent": name})
        return {"messages": [AIMessage(content=content, name=name)]}

    return node


def create_graph(checkpointer):
    fallback_configured = bool(settings.ANTHROPIC_API_KEY)
    logger.info(
        "graph.build",
        extra={"event": "graph", "fallback_llm": settings.ANTHROPIC_MODEL if fallback_configured else "disabled"},
    )

    # Router (structured output) — primary with Anthropic fallback.
    router_primary = build_primary_llm(streaming=False).with_structured_output(RouteDecision)
    fb_router = build_fallback_llm(streaming=False)
    router_llm = (
        router_primary.with_fallbacks([fb_router.with_structured_output(RouteDecision)])
        if fb_router
        else router_primary
    )

    # Synthesizer — primary with Anthropic fallback (streams to the user).
    synth_llm = build_llm(streaming=True)

    # Build each specialist as its own ReAct agent (own LLM + tools), each with a
    # node-level Anthropic fallback agent.
    specialist_nodes = {}
    for name, (tools, prompt) in _SPEC_CONFIG.items():
        primary_agent = create_react_agent(model=build_primary_llm(streaming=True), tools=tools)
        fb_llm = build_fallback_llm(streaming=True)
        fallback_agent = create_react_agent(model=fb_llm, tools=tools) if fb_llm else None
        specialist_nodes[name] = _make_specialist_node(name, primary_agent, fallback_agent, prompt)

    def supervisor_node(state: AgentState) -> dict:
        responded = [
            m.name for m in state["messages"]
            if isinstance(m, AIMessage) and getattr(m, "name", None) in SPECIALISTS
        ]
        # Hard cap to prevent runaway loops.
        if len(responded) >= MAX_SPECIALIST_STEPS:
            logger.info("supervisor.route", extra={"event": "graph", "next": "FINISH", "reason": "max steps"})
            return {"next": "FINISH"}

        sys = SUPERVISOR_PROMPT.format(
            client_id=state["client_id"],
            responded=", ".join(dict.fromkeys(responded)) or "none",
        )
        convo = [m for m in state["messages"] if not isinstance(m, SystemMessage)]
        decision: RouteDecision = router_llm.invoke([SystemMessage(content=sys), *convo])
        logger.info(
            "supervisor.route",
            extra={"event": "graph", "next": decision.next, "reason": decision.reason},
        )
        return {"next": decision.next}

    def synthesize_node(state: AgentState) -> dict:
        sys = SystemMessage(content=SYNTHESIS_PROMPT.format(client_id=state["client_id"]))
        convo = [m for m in state["messages"] if not isinstance(m, SystemMessage)]
        response = synth_llm.invoke([sys, *convo])
        return {"messages": [response]}

    def route(state: AgentState) -> str:
        return state["next"]

    builder = StateGraph(AgentState)
    builder.add_node("supervisor", supervisor_node)
    for name, node in specialist_nodes.items():
        builder.add_node(name, node)
    builder.add_node("synthesize", synthesize_node)

    builder.add_edge(START, "supervisor")
    builder.add_conditional_edges(
        "supervisor",
        route,
        {
            "portfolio": "portfolio",
            "market": "market",
            "securities": "securities",
            "risk": "risk",
            "performance": "performance",
            "FINISH": "synthesize",
        },
    )
    for name in specialist_nodes:
        builder.add_edge(name, "supervisor")
    builder.add_edge("synthesize", END)

    return builder.compile(checkpointer=checkpointer)

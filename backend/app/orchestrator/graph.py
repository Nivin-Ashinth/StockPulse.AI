from langgraph.graph import END, START, StateGraph
from app.orchestrator.nodes import (
    intelligence_node,
    parallel_research_node,
    sentiment_node,
    stock_monitor_node,
)
from app.orchestrator.state import InvestigationState


def build_investigation_graph():
    builder = StateGraph(InvestigationState)
    builder.add_node("stock_monitor", stock_monitor_node)
    builder.add_node("parallel_research", parallel_research_node)
    builder.add_node("sentiment_analysis", sentiment_node)
    builder.add_node("final_intelligence", intelligence_node)

    builder.add_edge(START, "stock_monitor")
    builder.add_edge("stock_monitor", "parallel_research")
    builder.add_edge("parallel_research", "sentiment_analysis")
    builder.add_edge("sentiment_analysis", "final_intelligence")
    builder.add_edge("final_intelligence", END)

    return builder.compile()


investigation_graph = build_investigation_graph()

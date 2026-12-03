from langgraph.graph import END, START, StateGraph
from sqlalchemy.orm import Session

from app.agents.nodes.action_planner import action_planner_node
from app.agents.nodes.change_investigator import change_investigator_node
from app.agents.nodes.coordinator import coordinator_node
from app.agents.nodes.knowledge_retriever import make_knowledge_retriever_node
from app.agents.nodes.log_investigator import log_investigator_node
from app.agents.nodes.notification import notification_node
from app.agents.nodes.risk_analyst import risk_analyst_node
from app.agents.nodes.synthesis import synthesis_node
from app.agents.state import InvestigationState

# Fixed node order per SRS Section 8 (Assumption: deterministic sequencing
# rather than concurrent fan-out, for a simpler-to-debug scaffold -- each node
# only reads its own state slice, so parallelizing later needs no interface
# change).
NODE_ORDER = [
    "coordinator",
    "log_investigator",
    "change_investigator",
    "knowledge_retriever",
    "risk_analyst",
    "synthesis",
    "action_planner",
    "notification",
]


def _coordinator_routing(state: InvestigationState) -> str:
    """Coordinator failure is the one fatal case: with no usable log evidence,
    nothing downstream has valid input, so the run ends here (SRS Section 18)."""
    if state.step_status.get("coordinator") == "failed":
        return END
    return "log_investigator"


def build_graph(db: Session):
    graph = StateGraph(InvestigationState)

    graph.add_node("coordinator", coordinator_node)
    graph.add_node("log_investigator", log_investigator_node)
    graph.add_node("change_investigator", change_investigator_node)
    graph.add_node("knowledge_retriever", make_knowledge_retriever_node(db))
    graph.add_node("risk_analyst", risk_analyst_node)
    graph.add_node("synthesis", synthesis_node)
    graph.add_node("action_planner", action_planner_node)
    graph.add_node("notification", notification_node)

    graph.add_edge(START, "coordinator")
    graph.add_conditional_edges("coordinator", _coordinator_routing, [END, "log_investigator"])
    graph.add_edge("log_investigator", "change_investigator")
    graph.add_edge("change_investigator", "knowledge_retriever")
    graph.add_edge("knowledge_retriever", "risk_analyst")
    graph.add_edge("risk_analyst", "synthesis")
    graph.add_edge("synthesis", "action_planner")
    graph.add_edge("action_planner", "notification")
    graph.add_edge("notification", END)

    return graph.compile()


def run_investigation(db: Session, initial_state: InvestigationState) -> InvestigationState:
    compiled = build_graph(db)
    result = compiled.invoke(initial_state)
    return InvestigationState(**result)

from langgraph.graph import StateGraph, START, END
from app.graph.state import AuditGraphState
from app.graph.nodes.recon import recon_node
from app.graph.nodes.asvs_evaluator import asvs_standards_evaluator_node
from app.graph.nodes.validator import evidence_validator_node
from app.graph.nodes.synthesizer import synthesizer_node


def create_security_audit_graph():
    workflow = StateGraph(AuditGraphState)
    workflow.add_node("recon", recon_node)
    workflow.add_node("standards_evaluator", asvs_standards_evaluator_node)
    workflow.add_node("validator", evidence_validator_node)
    workflow.add_node("synthesizer", synthesizer_node)
    workflow.add_edge(START, "recon")
    workflow.add_edge("recon", "standards_evaluator")
    workflow.add_edge("standards_evaluator", "validator")
    workflow.add_edge("validator", "synthesizer")
    workflow.add_edge("synthesizer", END)
    return workflow.compile()

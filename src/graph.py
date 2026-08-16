from __future__ import annotations

from langgraph.graph import END, START, StateGraph

from .agents import extracao, ingestao, publicacao, validacao
from .models import PipelineState


def build_graph():
    graph = StateGraph(PipelineState)
    graph.add_node("ingestao", ingestao)
    graph.add_node("extracao", extracao)
    graph.add_node("validacao", validacao)
    graph.add_node("publicacao", publicacao)
    graph.add_edge(START, "ingestao")
    graph.add_edge("ingestao", "extracao")
    graph.add_edge("extracao", "validacao")
    graph.add_edge("validacao", "publicacao")
    graph.add_edge("publicacao", END)
    return graph.compile()


pipeline = build_graph()


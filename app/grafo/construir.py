"""Construcción del grafo de planeación."""

from langgraph.graph import END, START, StateGraph
from langgraph.types import RetryPolicy, Send

from app.grafo.estado import Estado
from app.nodos import armar, clima, interpretar, matriz, planificar, rutear, ubicar, verificar


def _repartir(estado: Estado):
    return [Send("ubicar", {"tarea": tarea}) for tarea in estado.get("tareas", [])] + [
        Send("clima", estado)
    ]


def _siguiente(estado: Estado) -> str:
    return "armar" if estado["verificacion"].ok or estado.get("intentos", 0) >= 2 else "planificar"


def construir_grafo():
    builder = StateGraph(Estado)
    retry = RetryPolicy(max_attempts=3)
    for nombre, nodo in [
        ("interpretar", interpretar.nodo),
        ("ubicar", ubicar.nodo),
        ("clima", clima.nodo),
        ("matriz", matriz.nodo),
        ("planificar", planificar.nodo),
        ("rutear", rutear.nodo),
        ("verificar", verificar.nodo),
        ("armar", armar.nodo),
    ]:
        builder.add_node(
            nombre,
            nodo,
            retry_policy=retry
            if nombre in {"interpretar", "ubicar", "clima", "matriz", "rutear"}
            else None,
        )
    builder.add_edge(START, "interpretar")
    builder.add_conditional_edges("interpretar", _repartir, ["ubicar", "clima"])
    builder.add_edge(["ubicar", "clima"], "matriz")
    builder.add_edge("matriz", "planificar")
    builder.add_edge("planificar", "rutear")
    builder.add_edge("rutear", "verificar")
    builder.add_conditional_edges(
        "verificar", _siguiente, {"armar": "armar", "planificar": "planificar"}
    )
    builder.add_edge("armar", END)
    return builder.compile()


def mermaid() -> str:
    return construir_grafo().get_graph().draw_mermaid()

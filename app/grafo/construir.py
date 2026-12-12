"""Construcción del grafo de planeación."""

from langgraph.graph import END, START, StateGraph
from langgraph.types import RetryPolicy, Send

from app.grafo.estado import Estado
from app.llm import LimiteLLM
from app.nodos import (
    armar,
    cercanos,
    clima,
    interpretar,
    matriz,
    planificar,
    rutear,
    ubicar,
    verificar,
)
from app.textos import es_casa


def _repartir(estado: Estado):
    """Un `ubicar` por cada pendiente y otro para el origen, más `clima`, todos en paralelo.

    Lo que recibe `ubicar`: id, texto, nombre, categoria, generico y fecha.
    Lo que recibe `clima`: {"fecha": "YYYY-MM-DD"}.
    """
    origen_texto = estado.get("origen_texto", "")
    origen_busqueda = origen_texto
    if es_casa(origen_texto) and estado.get("origen_guardado"):
        origen_busqueda = estado["origen_guardado"]
    envios = [
        Send(
            "ubicar",
            {
                "id": "origen",
                "texto": origen_busqueda,
                "categoria": "casa",
                "nombre": origen_texto or "tu casa",
                "generico": False,
                "fecha": estado.get("fecha", ""),
            },
        )
    ]
    envios += [
        Send(
            "ubicar",
            {
                "id": p.id,
                "texto": p.lugar_texto,
                "nombre": p.nombre_lugar,
                "categoria": p.categoria,
                "generico": p.generico,
                "fecha": estado.get("fecha", ""),
            },
        )
        for p in estado.get("pendientes", [])
    ]
    envios.append(Send("clima", {"fecha": estado.get("fecha", "")}))
    return envios


def _siguiente(estado: Estado) -> str:
    verificacion = estado["verificacion"]
    problemas = getattr(verificacion, "problemas", [])
    if isinstance(verificacion, dict):
        problemas = verificacion.get("problemas", [])
    tipos = {getattr(p, "tipo", p.get("tipo") if isinstance(p, dict) else None) for p in problemas}
    if tipos and tipos == {"lugar_no_encontrado"}:
        return "armar"
    return "armar" if verificacion.ok or estado.get("intentos", 0) >= 2 else "planificar"


def construir_grafo():
    builder = StateGraph(Estado)
    retry = RetryPolicy(
        max_attempts=3,
        retry_on=lambda error: not isinstance(error, (LimiteLLM, interpretar.SinVueltas)),
    )
    for nombre, nodo in [
        ("interpretar", interpretar.nodo),
        ("ubicar", ubicar.nodo),
        ("clima", clima.nodo),
        ("cercanos", cercanos.nodo),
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
            if nombre in {"interpretar", "ubicar", "clima", "cercanos", "matriz", "rutear"}
            else None,
        )
    builder.add_edge(START, "interpretar")
    builder.add_conditional_edges("interpretar", _repartir, ["ubicar", "clima"])
    builder.add_edge(["ubicar", "clima"], "cercanos")
    builder.add_edge("cercanos", "matriz")
    builder.add_edge("matriz", "planificar")
    builder.add_conditional_edges(
        "planificar",
        lambda estado: "armar" if estado.get("sin_cambio") else "rutear",
        {"armar": "armar", "rutear": "rutear"},
    )
    builder.add_edge("rutear", "verificar")
    builder.add_conditional_edges(
        "verificar", _siguiente, {"armar": "armar", "planificar": "planificar"}
    )
    builder.add_edge("armar", END)
    return builder.compile()


def mermaid() -> str:
    return construir_grafo().get_graph().draw_mermaid()

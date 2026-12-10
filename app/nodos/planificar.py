"""Agente Planificador; código que prueba órdenes + IA que explica y escribe plan B."""

from app.plan import cargar_plan_demo


def nodo(estado) -> dict:
    """Propone las tareas y datos ilustrativos en el orden del ejemplo."""
    p = cargar_plan_demo()
    return {"orden": [t.id for t in p.tareas], "plan_b": p.plan_b}

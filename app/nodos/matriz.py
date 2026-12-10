"""Agente de matriz; en la versión real usará OpenTripPlanner."""

from app.plan import cargar_plan_demo


def nodo(estado) -> dict:
    """Devuelve matriz de demostración."""
    return {"matriz": {t.id: {} for t in cargar_plan_demo().tareas}}

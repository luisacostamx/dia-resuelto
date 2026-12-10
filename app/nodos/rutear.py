"""Agente Ruteador; en la versión real usará OpenTripPlanner."""

from app.plan import cargar_plan_demo


def nodo(estado) -> dict:
    """Devuelve el itinerario ilustrativo."""
    return {"itinerario": cargar_plan_demo().itinerario}

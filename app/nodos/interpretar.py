"""Agente Intérprete; en la versión real usará IA."""

from app.plan import cargar_plan_demo


def nodo(estado) -> dict:
    """Devuelve tareas demo del ejemplo."""
    plan = cargar_plan_demo()
    return {"tareas": plan.tareas, "supuestos": plan.supuestos}

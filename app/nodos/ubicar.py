"""Agente Ubicador; en la versión real usará Nominatim + IA."""

from app.plan import cargar_plan_demo


def nodo(estado) -> dict:
    """Ubica la tarea recibida con el lugar correspondiente del demo."""
    tarea = estado["tarea"]
    demo = next((t for t in cargar_plan_demo().tareas if t.id == tarea.id), tarea)
    return {"lugares": {demo.id: demo.lugar}}

"""Agente Ubicador: Nominatim + IA. Por ahora solo modo demo."""

from app.plan import cargar_plan_demo


def nodo(envio) -> dict:
    """Recibe {"id", "texto", "categoria"} y regresa {"lugares": {id: Lugar}}."""
    plan = cargar_plan_demo()
    if envio["id"] == "origen":
        return {"lugares": {"origen": plan.origen}}
    tarea = next((t for t in plan.tareas if t.id == envio["id"]), plan.tareas[0])
    return {"lugares": {envio["id"]: tarea.lugar}}

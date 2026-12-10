"""Agente Armador; en la versión real usará código."""

from app.plan import cargar_plan_demo


def nodo(estado) -> dict:
    """Construye el plan final usando la salida validada del ejemplo."""
    plan = cargar_plan_demo().model_copy(
        update={
            "mensaje_original": estado.get("mensaje", cargar_plan_demo().mensaje_original),
            "verificacion": estado.get("verificacion", cargar_plan_demo().verificacion),
        }
    )
    return {"plan": plan}

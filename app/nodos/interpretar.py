"""Agente Intérprete: convierte el mensaje en pendientes (IA). Por ahora solo modo demo."""

from app.grafo.tipos import Pendiente
from app.plan import cargar_plan_demo


def nodo(estado) -> dict:
    """Devuelve la interpretación del ejemplo."""
    plan = cargar_plan_demo()
    pendientes = [
        Pendiente(
            id=t.id,
            descripcion=t.descripcion,
            tipo=t.tipo,
            hora_fija=t.hora_fija[11:16] if t.hora_fija else None,
            duracion_min=t.duracion_min,
            lugar_texto=t.lugar.nombre,
            categoria="otro",
            que_llevar=t.que_llevar,
        )
        for t in plan.tareas
    ]
    return {
        "fecha": plan.fecha,
        "hora_salida": "08:30",
        "origen_texto": plan.origen.nombre,
        "regresa_a_origen": plan.regreso is not None,
        "pendientes": pendientes,
        "tareas": plan.tareas,
        "supuestos": plan.supuestos,
    }

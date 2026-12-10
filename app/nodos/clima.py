"""Agente Meteorólogo; usará Open-Meteo + IA para avisos."""

from app.plan import cargar_plan_demo


def nodo(estado) -> dict:
    """Devuelve clima y avisos ilustrativos."""
    p = cargar_plan_demo()
    return {"clima": p.clima, "avisos": p.avisos}

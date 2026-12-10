"""Estado compartido por los nodos LangGraph."""

from typing import Annotated, TypedDict

from app.plan import Lugar, Plan, PlanB, Tarea, Verificacion


def mezclar_diccionarios(izquierda: dict, derecha: dict) -> dict:
    return {**izquierda, **derecha}


class Estado(TypedDict, total=False):
    mensaje: str
    tareas: list[Tarea]
    lugares: Annotated[dict[str, Lugar], mezclar_diccionarios]
    clima: list
    avisos: list[str]
    matriz: dict
    orden: list[str]
    itinerario: list
    verificacion: Verificacion
    intentos: int
    plan_b: list[PlanB]
    supuestos: list[str]
    plan: Plan

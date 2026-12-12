"""Estado compartido por los nodos LangGraph.

Quién escribe cada campo:
- interpretar: fecha, hora_salida, origen_texto, regresa_a_origen, pendientes, supuestos
- ubicar (en paralelo, uno por pendiente y otro para "origen"): lugares, supuestos
- clima: clima, avisos
- matriz: tareas (pendiente + lugar, con hora_fija ISO), matriz (minutos entre ids)
- planificar: orden (ids de tareas), plan_b, supuestos
- rutear: itinerario
- verificar: verificacion, intentos
- armar: plan
- todos: notas (frases para personas que la pantalla muestra en cada paso)
"""

import operator
from typing import Annotated, TypedDict

from app.grafo.tipos import Pendiente
from app.plan import HoraClima, Lugar, Parada, Plan, PlanB, Tarea, Tramo, Verificacion


def mezclar_diccionarios(izquierda: dict, derecha: dict) -> dict:
    return {**(izquierda or {}), **(derecha or {})}


class Estado(TypedDict, total=False):
    mensaje: str
    fecha: str
    hora_salida: str | None  # None = la persona no lo dijo
    origen_guardado: str | None  # dirección de casa que manda la app, si la tiene
    origen_texto: str
    regresa_a_origen: bool
    pendientes: list[Pendiente]
    # id -> Lugar; "origen" es el punto de salida. Se mezcla porque ubicar corre en paralelo.
    lugares: Annotated[dict[str, Lugar], mezclar_diccionarios]
    clima: list[HoraClima]
    avisos: list[str]
    tareas: list[Tarea]
    # matriz[a][b] = minutos en transporte público de a a b (ids: "origen", "t1", ...)
    matriz: dict[str, dict[str, int]]
    orden: list[str]
    # planificar no encontró otro orden: se salta rutear/verificar y se arma.
    sin_cambio: bool
    itinerario: list[Tramo | Parada]
    verificacion: Verificacion
    intentos: int
    plan_b: list[PlanB]
    # Varios nodos agregan supuestos (algunos en paralelo); armar quita repetidos.
    supuestos: Annotated[list[str], operator.add]
    plan: Plan
    # Cada nodo agrega 1 o 2 frases para personas («Encontré Plaza del Sol»). Sin ids internos.
    notas: Annotated[list[str], operator.add]

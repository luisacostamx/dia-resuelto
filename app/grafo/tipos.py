"""Tipos intermedios entre nodos (no forman parte del contrato del plan)."""

from typing import Literal

from pydantic import BaseModel, ConfigDict

Categoria = Literal[
    "salud",
    "gobierno",
    "banco",
    "tienda",
    "mercado",
    "escuela",
    "trabajo",
    "casa",
    "evento",
    "otro",
]


class Pendiente(BaseModel):
    """Una vuelta tal como la entendió el Intérprete, todavía sin coordenadas."""

    model_config = ConfigDict(extra="forbid")
    id: str  # "t1", "t2", ...
    descripcion: str
    tipo: Literal["fija", "flexible"]
    hora_fija: str | None  # "HH:MM" solo si es fija
    duracion_min: int
    lugar_texto: str  # como lo dijo la persona: «el IMSS de la 34», «Plaza del Sol»
    categoria: Categoria
    que_llevar: list[str]
    despues_de: str | None = None


class Interpretacion(BaseModel):
    """Salida del Intérprete."""

    model_config = ConfigDict(extra="forbid")
    fecha: str  # "YYYY-MM-DD"
    hora_salida: str  # "HH:MM", hora más temprana a la que puede salir
    origen_texto: str
    regresa_a_origen: bool
    pendientes: list[Pendiente]
    supuestos: list[str]

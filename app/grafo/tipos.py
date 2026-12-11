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
    # Nombre corto como lo llama la persona, para mostrar: «UNIAT», «CEDI Patria», «el IMSS».
    nombre_lugar: str
    # Texto para buscar: nombre + dirección si la dio («CEDI Patria, C. Volcán Jorullo 4654…»).
    lugar_texto: str
    # True si no es un lugar concreto sino uno de un tipo: «una farmacia», «el súper más cercano».
    generico: bool
    categoria: Categoria
    que_llevar: list[str]
    # id del pendiente que debe terminar antes («después de», «al salir de», «luego»).
    despues_de: str | None
    # "HH:MM" si debe terminar antes de esa hora sin ser cita («antes de las 12»).
    hora_limite: str | None


class Interpretacion(BaseModel):
    """Salida del Intérprete."""

    model_config = ConfigDict(extra="forbid")
    fecha: str  # "YYYY-MM-DD"
    # "HH:MM" si la persona dijo a qué hora sale; None si no lo dijo (se calcula).
    hora_salida: str | None
    origen_texto: str
    regresa_a_origen: bool
    pendientes: list[Pendiente]
    supuestos: list[str]

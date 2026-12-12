"""Modelos del contrato plan v1."""

import json
from pathlib import Path
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field


class Modelo(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Horario(Modelo):
    abre: str
    cierra: str


class Lugar(Modelo):
    nombre: str
    direccion: str
    lat: float
    lon: float
    fuente: Literal["nominatim", "google", "denue", "gtfs", "supuesto"]
    horario: Horario | None


class Tarea(Modelo):
    id: str
    descripcion: str
    tipo: Literal["fija", "flexible"]
    hora_fija: str | None
    duracion_min: int
    lugar: Lugar
    que_llevar: list[str]
    despues_de: str | None = None
    hora_limite: str | None = None  # ISO; terminar antes de esta hora


class Ruta(Modelo):
    corta: str
    nombre: str
    color: str


class ParadaTransporte(Modelo):
    nombre: str
    lat: float
    lon: float
    parada_id: str
    codigo: str | None = None


class Paso(Modelo):
    modo: Literal["caminar", "camion", "macro", "tren", "electrico"]
    letrero: str | None = None
    ruta: Ruta | None
    sube_en: ParadaTransporte | None
    baja_en: ParadaTransporte | None
    sale: str
    llega: str
    distancia_m: float
    geometria: str


class Tramo(Modelo):
    tipo: Literal["tramo"]
    desde: str
    hasta: str
    sale: str
    llega: str
    duracion_min: int
    costo_mxn: float
    transbordos: int
    pasos: list[Paso]


class Parada(Modelo):
    tipo: Literal["parada"]
    tarea_id: str
    llegada: str
    salida: str
    margen_min: int
    lugar: Lugar


ElementoItinerario = Annotated[Tramo | Parada, Field(discriminator="tipo")]


class HoraClima(Modelo):
    hora: str
    temp_c: float
    prob_lluvia: int
    codigo: int


class Resumen(Modelo):
    sale_de_casa: str
    termina: str
    minutos_transporte: int
    minutos_caminando: int
    costo_total_mxn: float
    transbordos: int


class Problema(Modelo):
    tipo: Literal["llega_tarde", "cerrado", "ruta_inexistente", "sin_ruta", "lugar_no_encontrado"]
    detalle: str


class Verificacion(Modelo):
    ok: bool
    problemas: list[Problema]


class PlanB(Modelo):
    si: str
    entonces: str


class Fuente(Modelo):
    dato: str
    fuente: str
    corte: str


class Plan(Modelo):
    version: Literal[1]
    fecha: str
    mensaje_original: str
    origen: Lugar
    regreso: Lugar | None
    tareas: list[Tarea]
    itinerario: list[ElementoItinerario]
    clima: list[HoraClima]
    avisos: list[str]
    resumen: Resumen
    verificacion: Verificacion
    plan_b: list[PlanB]
    supuestos: list[str]
    fuentes: list[Fuente]


def cargar_plan_demo() -> Plan:
    ruta = Path(__file__).resolve().parents[1] / "ejemplos" / "plan-demo.json"
    return Plan.model_validate(json.loads(ruta.read_text(encoding="utf-8")))

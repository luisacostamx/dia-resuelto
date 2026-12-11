"""Resuelve pendientes genéricos cerca de los lugares del día."""

import math
import os

from app import config
from app.herramientas import google_places
from app.herramientas.nominatim import buscar
from app.plan import Lugar, cargar_plan_demo


def _distancia(a: tuple[float, float], b: tuple[float, float]) -> float:
    """Calcula distancia aproximada en metros entre coordenadas."""
    lat1, lon1 = map(math.radians, a)
    lat2, lon2 = map(math.radians, b)
    delta_lat = lat2 - lat1
    delta_lon = lon2 - lon1
    valor = math.sin(delta_lat / 2) ** 2
    valor += math.cos(lat1) * math.cos(lat2) * math.sin(delta_lon / 2) ** 2
    return 6_371_000 * 2 * math.asin(math.sqrt(valor))


def _valor(objeto, campo, predeterminado=None):
    """Lee campos en modelos Pydantic o diccionarios."""
    if isinstance(objeto, dict):
        return objeto.get(campo, predeterminado)
    return getattr(objeto, campo, predeterminado)


def _ancla(pendiente, pendientes, lugares):
    """Elige el destino relacionado o anterior, y como último recurso el origen."""
    dependencia = _valor(pendiente, "despues_de")
    if dependencia and dependencia in lugares:
        return lugares[dependencia]
    ident_actual = _valor(pendiente, "id")
    indice = next(
        (
            i
            for i, elemento in enumerate(pendientes)
            if _valor(elemento, "id") == ident_actual
        ),
        -1,
    )
    for anterior in reversed(pendientes[:indice]):
        ident = _valor(anterior, "id")
        if ident in lugares:
            return lugares[ident]
    return lugares.get("origen")


def nodo(estado) -> dict:
    """Encuentra una opción cercana para cada pendiente genérico."""
    if config.modo_demo():
        return {"lugares": {}, "supuestos": [], "notas": []}
    pendientes = estado.get("pendientes", [])
    lugares = estado.get("lugares", {})
    cambios = {}
    supuestos = []
    notas = []
    for pendiente in pendientes:
        if not _valor(pendiente, "generico", False):
            continue
        ident = _valor(pendiente, "id")
        ancla = _ancla(pendiente, pendientes, lugares)
        texto = _valor(pendiente, "lugar_texto", "")
        nombre_generico = _valor(pendiente, "nombre_lugar", texto)
        if ancla is None:
            notas.append(f"Busqué {nombre_generico} cerca de tu ruta")
            continue
        centro = (ancla.lat, ancla.lon)
        if os.getenv("GOOGLE_MAPS_API_KEY"):
            resultados = google_places.buscar(texto, cerca_de=centro)
        else:
            lat, lon = centro
            caja = (lon - 0.02, lat + 0.02, lon + 0.02, lat - 0.02)
            resultados = buscar(texto, viewbox=caja, bounded=True)
        if not resultados:
            notas.append(f"Busqué {nombre_generico} cerca de {ancla.nombre}")
            continue
        resultado = min(
            resultados,
            key=lambda item: _distancia(
                centro, (float(item["lat"]), float(item["lon"]))
            ),
        )
        fuente = "google" if os.getenv("GOOGLE_MAPS_API_KEY") else "nominatim"
        lugar = Lugar(
            nombre=str(resultado["nombre"]),
            direccion=str(resultado.get("direccion", "")),
            lat=float(resultado["lat"]),
            lon=float(resultado["lon"]),
            fuente=fuente,
            horario=None,
        )
        cambios[ident] = lugar
        supuestos.append(
            f"Elegí «{lugar.nombre}, {lugar.direccion}» por estar cerca de «{ancla.nombre}»"
        )
        notas.append(f"Busqué {nombre_generico} cerca de {ancla.nombre}")
    return {"lugares": cambios, "supuestos": supuestos, "notas": notas}

"""Resuelve pendientes genéricos cerca de los lugares del día."""

import math
import os
import re

from app import config
from app.herramientas import denue, google_places
from app.herramientas.nominatim import buscar
from app.plan import Lugar

_REFERENCIAS = re.compile(
    r"\b(?:cerca\s+de(?:l)?|junto\s+a(?:l)?|frente\s+a(?:l)?|por|sobre|en|de)\s+"
    r"((?:av(?:enida)?\.?|calz(?:ada)?\.?|calle)\s+.+)$|"
    r"\b(?:cerca\s+de(?:l)?|junto\s+a(?:l)?|frente\s+a(?:l)?|por|sobre)\s+(.+)$",
    re.IGNORECASE,
)
_BUSQUEDAS = {
    "súper": ("supermercado",),
    "super": ("supermercado",),
    "supermercado": ("supermercado",),
    "cajero": ("cajero automático", "atm"),
    "tortillas": ("tortillería",),
    "tortillería": ("tortillería",),
    "paquetería": ("paquetería", "DHL", "Estafeta", "FedEx", "Correos de México"),
    "banco": ("banco",),
    "farmacia": ("farmacia", "pharmacy"),
    "papelería": ("papelería",),
    "oxxo": ("Oxxo", "7-Eleven", "abarrotes"),
    "tienda": ("Oxxo", "abarrotes", "7-Eleven"),
}
_DENUE = {
    "súper": "supermercado",
    "super": "supermercado",
    "supermercado": "supermercado",
    "cajero": "cajero",
    "tortillas": "tortillería",
    "tortillería": "tortillería",
    "paquetería": "paquetería",
    "banco": "banco",
    "farmacia": "farmacia",
    "papelería": "papelería",
    "oxxo": "oxxo",
    "tienda": "oxxo",
}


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
    """Elige un lugar ubicado, priorizando la vuelta anterior y luego la siguiente."""
    dependencia = _valor(pendiente, "despues_de")
    if (
        dependencia
        and dependencia in lugares
        and _valor(lugares[dependencia], "fuente") != "supuesto"
    ):
        return lugares[dependencia]
    ident_actual = _valor(pendiente, "id")
    indice = next(
        (i for i, elemento in enumerate(pendientes) if _valor(elemento, "id") == ident_actual),
        -1,
    )
    if indice > 0:
        anterior = pendientes[indice - 1]
        ident = _valor(anterior, "id")
        if ident in lugares and _valor(lugares[ident], "fuente") != "supuesto":
            return lugares[ident]
    for siguiente in pendientes[indice + 1 :]:
        ident = _valor(siguiente, "id")
        if ident in lugares and _valor(lugares[ident], "fuente") != "supuesto":
            return lugares[ident]
    return lugares.get("origen")


def _ordenar_zmg(resultados: list[dict]) -> list[dict]:
    """Pone al final los resultados de Google a más de 20 km de la ZMG."""
    return sorted(
        resultados,
        key=lambda item: (
            _distancia(
                config.CENTRO_ZMG,
                (float(item["lat"]), float(item["lon"])),
            )
            > 20_000
        ),
    )


def _extraer_referencia(texto: str) -> str | None:
    """Extrae la ubicación explícita que aparece después del tipo de lugar."""
    coincidencia = _REFERENCIAS.search(texto.strip())
    if not coincidencia:
        return None
    referencia = next((grupo for grupo in coincidencia.groups() if grupo), "")
    referencia = re.split(r"[,;]", referencia, maxsplit=1)[0].strip(" .")
    return referencia or None


def _buscar_referencia(texto: str, centro: tuple[float, float]) -> list[dict]:
    """Geocodifica una referencia para usarla como ancla del genérico."""
    if os.getenv("GOOGLE_MAPS_API_KEY"):
        encontrados = google_places.buscar(texto, cerca_de=centro)
        if encontrados:
            return encontrados
    return buscar(texto, bounded=True)


def _consultas_nominatim(texto: str) -> tuple[str, ...]:
    """Devuelve consultas breves que Nominatim reconoce en español."""
    limpio = texto.casefold()
    for palabra, consultas in _BUSQUEDAS.items():
        if re.search(rf"\b{re.escape(palabra)}\b", limpio):
            return consultas
    return (texto,)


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
        texto = _valor(pendiente, "lugar_texto", "")
        nombre_generico = _valor(pendiente, "nombre_lugar", texto)
        ancla = _ancla(pendiente, pendientes, lugares)
        referencia = _extraer_referencia(texto)
        centro_base = (ancla.lat, ancla.lon) if ancla else config.CENTRO_ZMG
        if referencia:
            referencias = _buscar_referencia(referencia, centro_base)
            if referencias:
                ref = referencias[0]
                ancla = Lugar(
                    nombre=str(ref.get("nombre", referencia)),
                    direccion=str(ref.get("direccion", "")),
                    lat=float(ref["lat"]),
                    lon=float(ref["lon"]),
                    fuente="google" if os.getenv("GOOGLE_MAPS_API_KEY") else "nominatim",
                    horario=None,
                )
        if ancla is None:
            ancla = Lugar(
                nombre="centro",
                direccion="Centro de Guadalajara, Jalisco",
                lat=config.CENTRO_ZMG[0],
                lon=config.CENTRO_ZMG[1],
                fuente="supuesto",
                horario=None,
            )
            supuestos.append(f"Busqué {nombre_generico} en el centro; dime una referencia")
        centro = (ancla.lat, ancla.lon)
        resultados = []
        fuente = "nominatim"
        if os.getenv("GOOGLE_MAPS_API_KEY"):
            resultados = _ordenar_zmg(google_places.buscar(texto, cerca_de=centro))
            fuente = "google"
        if not resultados and os.getenv("DENUE_TOKEN"):
            consulta_denue = next(
                (
                    palabra
                    for tipo, palabra in _DENUE.items()
                    if re.search(rf"\b{re.escape(tipo)}\b", texto.casefold())
                ),
                None,
            )
            if consulta_denue:
                try:
                    resultados = denue.buscar(consulta_denue, centro, 800)
                except Exception:
                    resultados = []
                if resultados:
                    fuente = "denue"
        if not resultados:
            # Sin llave, o Google sin permiso o sin cuota: OpenStreetMap también conoce
            # farmacias, cajeros y Oxxos (amenity=pharmacy, atm, shop=convenience).
            lat, lon = centro
            caja = (lon - 0.015, lat + 0.015, lon + 0.015, lat - 0.015)
            fuente = "nominatim"
            for consulta in _consultas_nominatim(texto):
                resultados = buscar(consulta, viewbox=caja, bounded=True)
                if resultados:
                    break
        if not resultados:
            notas.append(f"Busqué {nombre_generico} cerca de {ancla.nombre}")
            continue
        resultado = min(
            resultados,
            key=lambda item: _distancia(centro, (float(item["lat"]), float(item["lon"]))),
        )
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

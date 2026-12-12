"""Cliente opcional de Google Places con caché local."""

import json
import logging
import os
import threading
import unicodedata
from datetime import date
from pathlib import Path

import httpx

from app.config import CAJA_ZMG
from app.plan import Horario

_URL = "https://places.googleapis.com/v1/places:searchText"
_LOG = logging.getLogger(__name__)
_avisados: set = set()


def _avisar(motivo) -> None:
    """Un solo aviso por motivo en el log; nunca incluye la llave."""
    if motivo not in _avisados:
        _avisados.add(motivo)
        _LOG.warning("Google Places no disponible (%s); uso OpenStreetMap", motivo)


_CACHE = Path(__file__).resolve().parents[2] / ".cache" / "google.json"
_LOCK = threading.Lock()


def _clave(
    texto: str,
    cerca_de: tuple[float, float] | None,
    radio_m: int,
) -> str:
    """Normaliza los parámetros que identifican una búsqueda."""
    normal = " ".join(unicodedata.normalize("NFKC", texto).casefold().split())
    return json.dumps([normal, cerca_de, radio_m], ensure_ascii=False, sort_keys=True)


def _leer_cache() -> dict[str, list[dict]]:
    """Lee la caché; si falta o está dañada, regresa vacía."""
    try:
        datos = json.loads(_CACHE.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    return datos if isinstance(datos, dict) else {}


def _escribir_cache(datos: dict[str, list[dict]]) -> None:
    """Guarda la caché de forma atómica."""
    _CACHE.parent.mkdir(parents=True, exist_ok=True)
    temporal = _CACHE.with_suffix(".tmp")
    temporal.write_text(json.dumps(datos, ensure_ascii=False), encoding="utf-8")
    temporal.replace(_CACHE)


def buscar(
    texto: str,
    cerca_de: tuple[float, float] | None = None,
    radio_m: int = 2000,
    client: httpx.Client | None = None,
) -> list[dict]:
    """Busca sitios con Places API (New), cuando hay una llave configurada."""
    llave = os.getenv("GOOGLE_MAPS_API_KEY")
    if not llave:
        return []
    clave = _clave(texto, cerca_de, radio_m)
    with _LOCK:
        cache = _leer_cache()
        if clave in cache:
            return cache[clave]
        propio = client is None
        http = client or httpx.Client(timeout=15.0)
        cuerpo = {
            "textQuery": texto,
            "languageCode": "es",
            "regionCode": "MX",
            "maxResultCount": 5,
        }
        if cerca_de:
            cuerpo["locationBias"] = {
                "circle": {
                    "center": {"latitude": cerca_de[0], "longitude": cerca_de[1]},
                    "radius": float(radio_m),
                }
            }
        else:
            oeste, norte, este, sur = CAJA_ZMG
            cuerpo["locationRestriction"] = {
                "rectangle": {
                    "low": {"latitude": sur, "longitude": oeste},
                    "high": {"latitude": norte, "longitude": este},
                }
            }
        try:
            respuesta = http.post(
                _URL,
                json=cuerpo,
                headers={
                    "X-Goog-Api-Key": llave,
                    "X-Goog-FieldMask": (
                        "places.displayName,places.formattedAddress,places.location,"
                        "places.regularOpeningHours,places.types,places.businessStatus"
                    ),
                },
                timeout=15.0,
            )
            if respuesta.status_code >= 400:
                # Llave sin permiso, cuota o caída de Google: se sigue con OpenStreetMap.
                _avisar(respuesta.status_code)
                return []
            resultados = []
            for item in respuesta.json().get("places", []):
                ubicacion = item.get("location", {})
                display = item.get("displayName", {}).get("text") or texto
                resultado = {
                    "nombre": display,
                    "direccion": item.get("formattedAddress", ""),
                    "lat": float(ubicacion["latitude"]),
                    "lon": float(ubicacion["longitude"]),
                    "categoria": ",".join(item.get("types", [])),
                    "tipo": "",
                    "horarios": item.get("regularOpeningHours", {}).get("periods", []),
                }
                resultados.append(resultado)
            cache[clave] = resultados
            _escribir_cache(cache)
            return resultados
        except httpx.HTTPError:
            _avisar("red")
            return []
        finally:
            if propio:
                http.close()


def horario_para(periods: list[dict], fecha: date) -> Horario | None:
    """Convierte los periodos de Google al horario del día solicitado."""
    dia_google = (fecha.weekday() + 1) % 7
    periodos = [p for p in periods if p.get("open", {}).get("day") == dia_google]
    if not periodos:
        return Horario(abre="00:00", cierra="00:00") if periods else None
    aperturas = [p["open"]["hour"] * 60 + p["open"].get("minute", 0) for p in periodos]
    cierres = []
    for periodo in periodos:
        cierre = periodo.get("close")
        if cierre is None:
            return Horario(abre="00:00", cierra="23:59")
        cierres.append(cierre["hour"] * 60 + cierre.get("minute", 0))
    abre = min(aperturas)
    cierra = max(cierres)
    return Horario(
        abre=f"{abre // 60:02d}:{abre % 60:02d}",
        cierra=f"{cierra // 60:02d}:{cierra % 60:02d}",
    )

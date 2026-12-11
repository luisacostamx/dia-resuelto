"""Cliente con caché y control de uso para Nominatim."""

import json
import threading
import time
import unicodedata
from pathlib import Path

import httpx

from app.config import CAJA_ZMG

_URL = "https://nominatim.openstreetmap.org/search"
_CACHE = Path(__file__).resolve().parents[2] / ".cache" / "nominatim.json"
_LOCK = threading.Lock()
_ULTIMA_PETICION = 0.0


def _normalizar(texto: str) -> str:
    """Normaliza espacios y mayúsculas para la clave de caché."""
    return " ".join(unicodedata.normalize("NFKC", texto).casefold().split())


def _leer_cache() -> dict[str, list[dict]]:
    """Lee el archivo de caché; un archivo inválido se trata como vacío."""
    try:
        datos = json.loads(_CACHE.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    return datos if isinstance(datos, dict) else {}


def _escribir_cache(datos: dict[str, list[dict]]) -> None:
    """Reemplaza la caché de forma atómica."""
    _CACHE.parent.mkdir(parents=True, exist_ok=True)
    temporal = _CACHE.with_suffix(".tmp")
    temporal.write_text(json.dumps(datos, ensure_ascii=False), encoding="utf-8")
    temporal.replace(_CACHE)


def _corta_direccion(texto: str) -> str:
    partes = [parte.strip() for parte in texto.split(",") if parte.strip()]
    return ", ".join(partes[:3])


def buscar(
    texto: str,
    client: httpx.Client | None = None,
    viewbox: tuple[float, float, float, float] | None = None,
    bounded: bool = True,
) -> list[dict]:
    """Busca un lugar en Jalisco y devuelve resultados con campos uniformes."""
    global _ULTIMA_PETICION
    clave = json.dumps(
        [_normalizar(texto), viewbox, bounded],
        ensure_ascii=False,
        sort_keys=True,
    )
    with _LOCK:
        cache = _leer_cache()
        if clave in cache:
            return cache[clave]
        espera = 1.0 - (time.monotonic() - _ULTIMA_PETICION)
        if espera > 0:
            time.sleep(espera)
        _ULTIMA_PETICION = time.monotonic()
        propio = client is None
        http = client or httpx.Client(timeout=15.0)
        try:
            oeste, norte, este, sur = viewbox or CAJA_ZMG
            respuesta = http.get(
                _URL,
                params={
                    "q": f"{texto}, Jalisco, México",
                    "format": "jsonv2",
                    "limit": 5,
                    "viewbox": f"{oeste},{norte},{este},{sur}",
                    "bounded": int(bounded),
                    "addressdetails": 1,
                },
                headers={
                    "User-Agent": "dia-resuelto/0.1 (hackaton Deskathon)",
                    "Accept-Language": "es",
                },
                timeout=15.0,
            )
            respuesta.raise_for_status()
            resultados = []
            for item in respuesta.json():
                display = str(item.get("display_name", ""))
                resultados.append(
                    {
                        "nombre": item.get("name") or display.split(",", 1)[0],
                        "direccion": _corta_direccion(display),
                        "lat": float(item["lat"]),
                        "lon": float(item["lon"]),
                        "categoria": item.get("category", ""),
                        "tipo": item.get("type", ""),
                    }
                )
            cache[clave] = resultados
            _escribir_cache(cache)
            return resultados
        finally:
            if propio:
                http.close()

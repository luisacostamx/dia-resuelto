"""Cliente del Directorio Estadístico Nacional de Unidades Económicas (DENUE)."""

import json
import logging
import os
import re
import threading
import unicodedata
from pathlib import Path
from urllib.parse import quote

import httpx

_URL = "https://www.inegi.org.mx/app/api/denue/v1/consulta/Buscar"
_CACHE = Path(__file__).resolve().parents[2] / ".cache" / "denue.json"
_LOCK = threading.Lock()
_LOG = logging.getLogger(__name__)
_AVISADO = False


def _clave(texto: str, cerca_de: tuple[float, float], metros: int) -> str:
    """Normaliza la búsqueda para identificarla en caché."""
    normal = " ".join(unicodedata.normalize("NFKC", texto).casefold().split())
    return json.dumps([normal, cerca_de, metros], ensure_ascii=False)


def _leer_cache() -> dict[str, list[dict]]:
    """Lee la caché; ante ausencia o JSON inválido devuelve un mapa vacío."""
    try:
        datos = json.loads(_CACHE.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    return datos if isinstance(datos, dict) else {}


def _escribir_cache(datos: dict[str, list[dict]]) -> None:
    """Guarda la caché mediante reemplazo atómico."""
    _CACHE.parent.mkdir(parents=True, exist_ok=True)
    temporal = _CACHE.with_suffix(".tmp")
    temporal.write_text(json.dumps(datos, ensure_ascii=False), encoding="utf-8")
    temporal.replace(_CACHE)


_MINUSCULAS = {"de", "del", "la", "las", "los", "el", "y", "e", "en", "a", "al", "con", "para"}
_SIGLAS = {
    "IMSS",
    "ISSSTE",
    "CFE",
    "SAT",
    "UMF",
    "HGZ",
    "HGR",
    "DIF",
    "SEP",
    "UDG",
    "UAG",
    "ITESO",
    "SA",
    "CV",
    "SC",
    "IPN",
    "INE",
    "SIAPA",
    "OXXO",
    "BBVA",
    "HSBC",
    "CETIS",
    "CBTIS",
}


_SUC = re.compile(r"\bSUC\b\.?\s*(?:(?=[A-Z0-9]*\d)[A-Z0-9]+\b)?")
_COLA = re.compile(r"(?:\s+(?:GDL|GDN|GDM|ZAP|TLAQ|(?=[A-Z0-9]*\d)[A-Z0-9]{4,})\.?)+$")


def limpiar_sucursal(texto: str) -> str:
    """«OXXO SUC 50CR6 ANDADOR ZARAGOZA GDL» → «OXXO ANDADOR ZARAGOZA»: sin claves internas."""
    if not _SUC.search(texto):
        return texto
    limpio = _COLA.sub("", _SUC.sub(" ", texto))
    limpio = re.sub(r"^7 ELEVEN\b", "7-ELEVEN", " ".join(limpio.split()))
    return limpio or texto


def formato_nombre(texto: str) -> str:
    """«FARMACIA CARREY» → «Farmacia Carrey»; respeta siglas (IMSS, CFE) y artículos."""
    if not texto or texto != texto.upper():
        return texto
    texto = limpiar_sucursal(texto)
    palabras = []
    for indice, palabra in enumerate(texto.split()):
        limpia = palabra.strip(".,;:()")
        if limpia in _SIGLAS:
            palabras.append(palabra)
        elif indice and limpia.casefold() in _MINUSCULAS:
            palabras.append(palabra.casefold())
        elif limpia == "7-ELEVEN":
            palabras.append(palabra.replace("7-ELEVEN", "7-Eleven"))
        elif limpia == "NO":
            palabras.append(palabra.replace("NO", "No."))
        else:
            palabras.append(palabra.capitalize())
    return " ".join(palabras)


# En escuelas y clínicas el número ES el nombre («Preparatoria 5», «UMF 46»): ubicar lo
# usa para no confundir la 46 con la 34.
_INSTITUCION_NUMERADA = re.compile(
    r"\b(?:cl[ií]nica|umf|hgz|hgr|hospital|unidad|m[oó]dulo|escuela|primaria|secundaria|"
    r"telesecundaria|preparatoria|prepa|cbtis|cetis|conalep|consultorio|centro de salud|"
    r"preescolar|kinder|jard[ií]n de niños|medicina familiar)\b",
    re.IGNORECASE,
)


def sin_numero_de_tienda(nombre: str) -> str:
    """«Office Max 197» → «Office Max»; respeta «Hospital General Regional No. 46»."""
    if _INSTITUCION_NUMERADA.search(nombre):
        return nombre
    limpio = re.sub(r"(?<!\bNo\.)(?<!\bNo)\s+#?\d{1,5}$", "", nombre)
    return limpio or nombre


def _formatear(resultado: dict) -> dict:
    return resultado | {
        "nombre": sin_numero_de_tienda(formato_nombre(resultado.get("nombre", ""))),
        "direccion": formato_nombre(resultado.get("direccion", "")),
    }


def _avisar() -> None:
    """Registra un único aviso sin incluir detalles que puedan contener el token."""
    global _AVISADO
    if not _AVISADO:
        _AVISADO = True
        _LOG.warning("DENUE no disponible; continúo con la siguiente fuente")


def buscar(
    palabra: str,
    cerca_de: tuple[float, float],
    metros: int,
    client: httpx.Client | None = None,
) -> list[dict]:
    """Busca negocios y devuelve campos compatibles con Nominatim."""
    token = os.getenv("DENUE_TOKEN")
    if not token:
        return []
    radio = min(max(int(metros), 0), 5000)
    clave = _clave(palabra, cerca_de, radio)
    with _LOCK:
        cache = _leer_cache()
        if clave in cache:
            return [_formatear(r) for r in cache[clave]]
        propio = client is None
        http = client
        try:
            if http is None:
                http = httpx.Client(timeout=8.0)
            lat, lon = cerca_de
            url = f"{_URL}/{quote(palabra, safe='')}/{lat},{lon}/{radio}/{quote(token, safe='')}"
            respuesta = http.get(url, timeout=8.0)
            respuesta.raise_for_status()
            try:
                items = respuesta.json()
            except (ValueError, json.JSONDecodeError):
                if respuesta.text.strip() == "No hay resultados.":
                    return []
                raise
            if not isinstance(items, list):
                raise ValueError("Respuesta DENUE inválida")
            resultados = []
            for item in items:
                calle = str(item.get("Calle", "")).strip()
                numero = str(item.get("Num_Exterior", "")).strip()
                colonia = str(item.get("Colonia", "")).strip()
                direccion = " ".join(parte for parte in (calle, numero) if parte)
                if colonia:
                    direccion = f"{direccion}, {colonia}" if direccion else colonia
                resultados.append(
                    {
                        "nombre": str(item.get("Nombre") or item.get("Razon_social") or ""),
                        "direccion": direccion,
                        "lat": float(item["Latitud"]),
                        "lon": float(item["Longitud"]),
                        "categoria": str(item.get("Clase_actividad", "")),
                    }
                )
            if resultados:
                cache[clave] = resultados
                _escribir_cache(cache)
            return [_formatear(r) for r in resultados]
        except Exception:
            _avisar()
            return []
        finally:
            if propio and http is not None:
                try:
                    http.close()
                except Exception:
                    _avisar()

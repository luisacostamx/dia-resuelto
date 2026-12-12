"""Agente Ubicador: encuentra lugares concretos con Google o Nominatim."""

import math
import os
import re
from datetime import date

from app import config
from app.herramientas import denue, google_places
from app.herramientas.nominatim import buscar
from app.plan import Horario, Lugar, cargar_plan_demo
from app.textos import coincide_numero, es_casa, numeros_de_lugar

_HORARIOS = {
    "salud": ("07:00", "20:00"),
    "gobierno": ("08:30", "15:00"),
    "banco": ("09:00", "16:00"),
    "tienda": ("10:00", "21:00"),
    "mercado": ("07:00", "15:00"),
    "escuela": ("07:00", "19:00"),
    "evento": None,
}
_PALABRAS = re.compile(r"\b(?:el|la|de la|de|mi)\b", re.IGNORECASE)
_CENTROS_DENUE = (
    (20.6736, -103.3440),
    (20.7214, -103.3916),
    (20.6409, -103.3117),
    (20.6150, -103.4100),
    (20.6400, -103.2650),
)
_TIPOS_DENUE = {
    "salud": ("hospital", "médic", "clínic", "consultori", "salud", "laborator"),
    "banco": ("banco", "financ", "crédito"),
    "tienda": ("tienda", "comercio", "abarrote", "autoservicio", "supermercado"),
    "gobierno": ("gobierno", "públic", "administración"),
    "escuela": ("escuela", "educación", "colegio", "universidad"),
}
_IGNORAR_NOMBRE = {
    "a",
    "al",
    "algunos",
    "con",
    "de",
    "del",
    "el",
    "en",
    "la",
    "las",
    "los",
    "mi",
    "por",
    "para",
    "un",
    "una",
    "y",
}


def _variantes(texto: str) -> list[str]:
    """Prepara formas breves de búsqueda para direcciones entre paréntesis."""
    variantes = [texto]
    entre_parentesis = re.search(r"\(([^()]*)\)", texto)
    sin_parentesis = re.sub(r"\s*\([^()]*\)", "", texto).strip()
    if entre_parentesis:
        variantes.extend([entre_parentesis.group(1).strip(), sin_parentesis])
    direccion_base = entre_parentesis.group(1).strip() if entre_parentesis else texto
    sin_numero = re.sub(r"\b(\D+?)\s+\d+[A-Za-z]?\b", r"\1", direccion_base, count=1)
    sin_numero = re.sub(r"\s+,", ",", sin_numero)
    variantes.extend([sin_numero, texto.replace(" en ", ", "), _PALABRAS.sub(" ", texto)])
    return variantes


def _extraer_zona(texto: str) -> str | None:
    """Extrae la colonia o zona indicada al final del nombre personal."""
    coincidencias = list(re.finditer(r"\ben\s+([^,;]+)", texto, re.I))
    if not coincidencias:
        return None
    coincidencia = coincidencias[-1]
    zona = coincidencia.group(1).strip(" .")
    prefijo_zona = re.match(
        r"^(?:(?:la\s+)?colonia|col\.?|fraccionamiento|fracc\.?|(?:el\s+)?barrio)\s+",
        zona,
        re.I,
    )
    contexto_casa = re.search(r"\bcasa\b", texto[: coincidencia.start()], re.I)
    if not prefijo_zona and not contexto_casa:
        return None
    zona = re.sub(
        r"^(?:(?:la\s+)?colonia|col\.?|fraccionamiento|fracc\.?|(?:el\s+)?barrio)\s+",
        "",
        zona,
        flags=re.I,
    ).strip(" .")
    return zona or None


def _distancia(a: tuple[float, float], b: tuple[float, float]) -> float:
    """Calcula la distancia aproximada entre dos coordenadas."""
    lat1, lon1 = map(math.radians, a)
    lat2, lon2 = map(math.radians, b)
    valor = math.sin((lat2 - lat1) / 2) ** 2
    valor += math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
    return 6_371_000 * 2 * math.asin(math.sqrt(valor))


def _palabras_significativas(texto: str) -> set[str]:
    """Extrae palabras útiles para comparar el nombre solicitado y DENUE."""
    palabras = re.findall(r"[\wáéíóúñ]+", texto.casefold())
    return {
        palabra
        for palabra in palabras
        if palabra.isalpha() and len(palabra) > 1 and palabra not in _IGNORAR_NOMBRE
    }


def _buscar_denue(texto: str, categoria: str) -> list[dict]:
    """Busca en DENUE por número o nombre y filtra coincidencias débiles."""
    numeros = numeros_de_lugar(texto)
    if numeros:
        encontrados = []
        for numero in numeros:
            for centro in _CENTROS_DENUE:
                for resultado in denue.buscar(numero, centro, 5000):
                    nombre = str(resultado.get("nombre", ""))
                    actividad = str(resultado.get("categoria", ""))
                    contenido = f"{nombre} {actividad}".casefold()
                    if not coincide_numero(texto, nombre):
                        continue
                    palabras_tipo = _TIPOS_DENUE.get(categoria)
                    if palabras_tipo and not any(p in contenido for p in palabras_tipo):
                        continue
                    encontrados.append(resultado)
        return encontrados

    solicitadas = _palabras_significativas(texto)
    if not solicitadas:
        return []
    encontrados = denue.buscar(texto, _CENTROS_DENUE[0], 5000)
    return [
        resultado
        for resultado in encontrados
        if len(
            solicitadas
            & _palabras_significativas(
                f"{resultado.get('nombre', '')} {resultado.get('categoria', '')}"
            )
        )
        >= 2
    ]


def _parte_que_donde(texto: str) -> tuple[str, str] | None:
    """Separa una descripción de lugar de su referencia final."""
    coincidencias = list(re.finditer(r"\s+(?:de|en|sobre|por)\s+", texto, re.I))
    for coincidencia in reversed(coincidencias):
        que = texto[: coincidencia.start()].strip()
        donde = texto[coincidencia.end() :].strip(" .")
        if que and donde and not re.fullmatch(r"(?:el|la|los|las|un|una|\d+)", donde, re.I):
            return que, donde
    return None


def _buscar_cerca(que: str, centro: tuple[float, float], google: bool) -> list[dict]:
    """Busca un nombre dentro de una caja pequeña alrededor de su referencia."""
    if google:
        return google_places.buscar(que, cerca_de=centro)
    lat, lon = centro
    caja = (lon - 0.02, lat + 0.02, lon + 0.02, lat - 0.02)
    return buscar(que, viewbox=caja, bounded=True)


def nodo(envio) -> dict:
    """Geocodifica un lugar concreto o deja un genérico para cercanos."""
    plan = cargar_plan_demo()
    if config.modo_demo():
        if envio["id"] == "origen":
            lugar = plan.origen
            nota = f"Encontré {lugar.nombre} en {lugar.direccion}"
            return {
                "lugares": {"origen": lugar},
                "supuestos": [],
                "notas": [nota],
            }
        tarea = next((t for t in plan.tareas if t.id == envio["id"]), plan.tareas[0])
        lugar = tarea.lugar
        nota = f"Encontré {lugar.nombre} en {lugar.direccion}"
        return {
            "lugares": {envio["id"]: lugar},
            "supuestos": [],
            "notas": [nota],
        }

    ident = envio["id"]
    texto = envio["texto"]
    nombre = envio.get("nombre", texto)
    if envio.get("generico", False):
        return {
            "lugares": {},
            "supuestos": [],
            "notas": [f"Buscaré «{texto}» cerca de tu ruta"],
        }

    if ident == "origen" and es_casa(texto):
        # «Mi casa» no se busca en el mapa: sin dirección guardada, se supone el Centro y se dice.
        lat, lon = config.CENTRO_ZMG
        aviso = (
            "No sé de dónde sales: calculé desde el Centro de Guadalajara. "
            "Guarda tu dirección en la app para que las horas sean exactas."
        )
        lugar = Lugar(
            nombre=nombre or "tu casa",
            direccion="Centro de Guadalajara, Jalisco (supuesto)",
            lat=lat,
            lon=lon,
            fuente="supuesto",
            horario=None,
        )
        return {"lugares": {ident: lugar}, "supuestos": [aviso], "notas": [aviso]}

    def _validos(encontrados):
        # Si se pidió «clínica 46», un resultado con otro número (la 34) no sirve.
        return [
            r
            for r in encontrados or []
            if coincide_numero(texto, f"{r.get('nombre', '')} {r.get('direccion', '')}")
        ]

    categoria = envio.get("categoria", "otro")
    fecha = date.fromisoformat(envio["fecha"]) if envio.get("fecha") else None
    resultados = []
    fuente = ""
    horarios = None
    variantes = []
    intentados = set()
    for variante in _variantes(texto):
        consulta = " ".join(variante.split())
        clave = consulta.casefold()
        if clave and clave not in intentados and len(intentados) < 4:
            intentados.add(clave)
            variantes.append(consulta)
    if os.getenv("GOOGLE_MAPS_API_KEY"):
        for consulta in variantes:
            resultados = _validos(google_places.buscar(consulta))
            if resultados:
                fuente = "google"
                horarios = resultados[0].get("horarios")
                break
    if not resultados:
        for consulta in variantes:
            resultados = _validos(buscar(consulta))
            if resultados:
                fuente = "nominatim"
                break
    # DENUE es un directorio de negocios: no conoce parques ni plazas. Va después de
    # OpenStreetMap y rescata lo que éste no tiene (p. ej. «la 46 del IMSS»).
    if not resultados and os.getenv("DENUE_TOKEN"):
        try:
            resultados = _validos(_buscar_denue(texto, categoria))
        except Exception:
            resultados = []
        if resultados:
            fuente = "denue"

    zona_aproximada = None
    if not resultados:
        zona_aproximada = _extraer_zona(texto)
        if zona_aproximada:
            if os.getenv("GOOGLE_MAPS_API_KEY"):
                resultados = google_places.buscar(zona_aproximada)
                fuente = "google" if resultados else ""
            if not resultados:
                resultados = buscar(zona_aproximada)
                fuente = "nominatim" if resultados else ""

    referencia_aproximada = None
    if not resultados:
        partes = _parte_que_donde(texto)
        if partes:
            que, donde = partes
            ubicaciones = []
            fuente_referencia = ""
            if os.getenv("GOOGLE_MAPS_API_KEY"):
                ubicaciones = google_places.buscar(donde)
                if ubicaciones:
                    fuente_referencia = "google"
            if not ubicaciones:
                ubicaciones = buscar(donde)
                if ubicaciones:
                    fuente_referencia = "nominatim"
            if not ubicaciones:
                avenida = f"Avenida {donde}"
                if os.getenv("GOOGLE_MAPS_API_KEY"):
                    ubicaciones = google_places.buscar(avenida)
                    if ubicaciones:
                        fuente_referencia = "google"
                if not ubicaciones:
                    ubicaciones = buscar(avenida)
                    if ubicaciones:
                        fuente_referencia = "nominatim"
            if ubicaciones:
                referencia = min(
                    ubicaciones,
                    key=lambda item: _distancia(
                        config.CENTRO_ZMG,
                        (float(item["lat"]), float(item["lon"])),
                    ),
                )
                centro = (float(referencia["lat"]), float(referencia["lon"]))
                usa_google = bool(os.getenv("GOOGLE_MAPS_API_KEY"))
                resultados = _validos(_buscar_cerca(que, centro, usa_google))
                fuente_cercana = "google" if usa_google else "nominatim"
                if not resultados and usa_google:
                    lat, lon = centro
                    caja = (lon - 0.02, lat + 0.02, lon + 0.02, lat - 0.02)
                    resultados = _validos(buscar(que, viewbox=caja, bounded=True))
                    fuente_cercana = "nominatim"
                if resultados:
                    resultados.sort(
                        key=lambda item: _distancia(
                            centro,
                            (float(item["lat"]), float(item["lon"])),
                        )
                    )
                    fuente = fuente_cercana
                    if fuente == "google":
                        horarios = resultados[0].get("horarios")
                else:
                    resultados = [referencia]
                    fuente = fuente_referencia
                    referencia_aproximada = donde

    supuestos = []
    if resultados:
        if os.getenv("GOOGLE_MAPS_API_KEY"):
            resultados.sort(
                key=lambda item: (
                    _distancia(
                        config.CENTRO_ZMG,
                        (float(item["lat"]), float(item["lon"])),
                    )
                    > 20_000
                )
            )
        resultado = resultados[0]
        direccion = str(resultado.get("direccion", ""))
        lugar = Lugar(
            nombre=nombre,
            direccion=direccion,
            lat=float(resultado["lat"]),
            lon=float(resultado["lon"]),
            fuente=fuente,
            horario=None,
        )
        if referencia_aproximada:
            supuestos.append(
                f"Ubicación aproximada: usé «{referencia_aproximada}»; dime la dirección exacta"
            )
        elif zona_aproximada:
            supuestos.append(
                f"Ubicación aproximada: usé la colonia «{zona_aproximada}»; "
                "dime la dirección exacta"
            )
        elif fuente == "denue":
            supuestos.append(f"Encontré {nombre} en {direccion} (directorio del INEGI)")
        else:
            supuestos.append(f"Encontré {nombre} en {direccion}")
    else:
        lat, lon = config.CENTRO_ZMG
        lugar = Lugar(
            nombre=nombre,
            direccion="Centro de Guadalajara, Jalisco",
            lat=lat,
            lon=lon,
            fuente="supuesto",
            horario=None,
        )
        supuestos.append(f"No encontré «{nombre}»: necesito su dirección")

    if ident != "origen":
        horario_google = None
        if fuente == "google" and horarios is not None and fecha:
            horario_google = google_places.horario_para(horarios, fecha)
        if horario_google is not None:
            lugar.horario = horario_google
        else:
            estimado = _HORARIOS.get(categoria)
            if estimado:
                lugar.horario = Horario(abre=estimado[0], cierra=estimado[1])
                supuestos.append(f"Horario de «{nombre}» estimado por tipo de lugar")
    return {"lugares": {ident: lugar}, "supuestos": supuestos, "notas": [supuestos[0]]}

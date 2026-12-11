"""Agente Ubicador: encuentra lugares concretos con Google o Nominatim."""

import os
import re
from datetime import date

from app import config
from app.herramientas import google_places
from app.herramientas.nominatim import buscar
from app.plan import Horario, Lugar, cargar_plan_demo
from app.textos import coincide_numero, es_casa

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
    coincidencias = list(re.finditer(r"\ben\s+([^,;]+)|\bde la colonia\s+([^,;]+)", texto, re.I))
    if not coincidencias:
        return None
    coincidencia = coincidencias[-1]
    zona = (coincidencia.group(1) or coincidencia.group(2) or "").strip(" .")
    return zona or None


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

    supuestos = []
    if resultados:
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
        if zona_aproximada:
            supuestos.append(
                f"Ubicación aproximada: usé la colonia «{zona_aproximada}»; "
                "dime la dirección exacta"
            )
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

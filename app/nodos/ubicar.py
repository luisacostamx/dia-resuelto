"""Agente Ubicador: resuelve pendientes con Nominatim."""

import re

from app import config
from app.herramientas.nominatim import buscar
from app.plan import Horario, Lugar, cargar_plan_demo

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


def nodo(envio) -> dict:
    """Geocodifica el lugar y devuelve supuestos de ubicación y horario."""
    plan = cargar_plan_demo()
    if config.modo_demo():
        if envio["id"] == "origen":
            return {"lugares": {"origen": plan.origen}, "supuestos": []}
        tarea = next((t for t in plan.tareas if t.id == envio["id"]), plan.tareas[0])
        return {"lugares": {envio["id"]: tarea.lugar}, "supuestos": []}

    texto = envio["texto"]
    categoria = envio["categoria"]
    variantes = [texto]
    entre_parentesis = re.search(r"\(([^()]*)\)", texto)
    sin_parentesis = re.sub(r"\s*\([^()]*\)", "", texto).strip()
    if entre_parentesis:
        variantes.extend([entre_parentesis.group(1).strip(), sin_parentesis])
    direccion_base = entre_parentesis.group(1).strip() if entre_parentesis else texto
    sin_numero = re.sub(
        r"\b(\D+?)\s+\d+[A-Za-z]?\b", r"\1", direccion_base, count=1
    )
    sin_numero = re.sub(r"\s+,", ",", sin_numero)
    variantes.extend(
        [sin_numero, texto.replace(" en ", ", "), _PALABRAS.sub(" ", texto)]
    )
    resultados = []
    intentados = set()
    for variante in variantes:
        clave = " ".join(variante.split()).casefold()
        if not clave or clave in intentados or len(intentados) >= 4:
            continue
        intentados.add(clave)
        resultados = buscar(" ".join(variante.split()))
        if resultados:
            break
    supuestos = []
    if resultados:
        resultado = resultados[0]
        nombre = str(resultado["nombre"])
        direccion = str(resultado["direccion"])
        lugar = Lugar(
            nombre=nombre,
            direccion=direccion,
            lat=float(resultado["lat"]),
            lon=float(resultado["lon"]),
            fuente="nominatim",
            horario=None,
        )
        supuestos.append(f"Tomé «{texto}» como «{nombre}, {direccion}»")
    else:
        lat, lon = config.CENTRO_ZMG
        nombre = texto
        direccion = "Centro de Guadalajara, Jalisco"
        lugar = Lugar(
            nombre=nombre,
            direccion=direccion,
            lat=lat,
            lon=lon,
            fuente="supuesto",
            horario=None,
        )
        supuestos.append(f"No encontré «{texto}»: escribe su dirección para ubicarlo")
    horario = None if envio["id"] == "origen" else _HORARIOS.get(categoria)
    if horario:
        lugar.horario = Horario(abre=horario[0], cierra=horario[1])
        supuestos.append(f"Horario de «{lugar.nombre}» estimado por tipo de lugar")
    return {"lugares": {envio["id"]: lugar}, "supuestos": supuestos}

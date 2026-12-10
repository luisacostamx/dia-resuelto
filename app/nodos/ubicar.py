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
    resultados = buscar(texto)
    if not resultados:
        # Variantes: «Ciudad del Sol en Zapopan» → «Ciudad del Sol, Zapopan», luego sin
        # artículos. Cada intento respeta el límite de 1 petición por segundo.
        con_coma = " ".join(texto.replace(" en ", ", ").split())
        simplificado = " ".join(_PALABRAS.sub(" ", con_coma).split())
        intentados = {texto.casefold()}
        for variante in (con_coma, simplificado):
            if resultados or not variante or variante.casefold() in intentados:
                continue
            intentados.add(variante.casefold())
            resultados = buscar(variante)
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
        nombre = "Centro de Guadalajara"
        direccion = "Centro de Guadalajara, Jalisco"
        lugar = Lugar(
            nombre=nombre,
            direccion=direccion,
            lat=lat,
            lon=lon,
            fuente="supuesto",
            horario=None,
        )
        supuestos.append(f"No encontré «{texto}»; usé el centro de Guadalajara: confírmalo")
    horario = None if envio["id"] == "origen" else _HORARIOS.get(categoria)
    if horario:
        lugar.horario = Horario(abre=horario[0], cierra=horario[1])
        supuestos.append(f"Horario de «{lugar.nombre}» estimado por tipo de lugar")
    return {"lugares": {envio["id"]: lugar}, "supuestos": supuestos}

"""Agente Armador: ensambla el estado en el contrato Plan v1."""

from datetime import datetime

from app.plan import (
    Fuente,
    Plan,
    PlanB,
    Resumen,
    Verificacion,
)
from app.textos import humanizar


def _valor(objeto, nombre, predeterminado=None):
    """Lee un campo tanto de un modelo Pydantic como de un diccionario."""
    if isinstance(objeto, dict):
        return objeto.get(nombre, predeterminado)
    return getattr(objeto, nombre, predeterminado)


def _hora_primero(itinerario):
    """Devuelve la salida del primer tramo del itinerario."""
    for elemento in itinerario:
        if _valor(elemento, "tipo") == "tramo":
            return _valor(elemento, "sale")
    if itinerario:
        elemento = itinerario[0]
        return _valor(elemento, "llegada") or _valor(elemento, "salida")
    return ""


def _hora_ultimo(itinerario):
    """Devuelve el fin del último elemento del itinerario."""
    if not itinerario:
        return ""
    elemento = itinerario[-1]
    return _valor(elemento, "llega") or _valor(elemento, "salida")


def _resumen(itinerario) -> Resumen:
    """Calcula totales de transporte, caminata, costo y transbordos."""
    transporte = 0
    caminando = 0
    costo = 0.0
    transbordos = 0
    for tramo in itinerario:
        if _valor(tramo, "tipo") != "tramo":
            continue
        pasos = _valor(tramo, "pasos", []) or []
        caminata_tramo = 0
        transporte_tramo = 0
        for paso in pasos:
            sale = datetime.fromisoformat(_valor(paso, "sale"))
            llega = datetime.fromisoformat(_valor(paso, "llega"))
            minutos = max(0, int((llega - sale).total_seconds() // 60))
            if _valor(paso, "modo") == "caminar":
                caminando += minutos
                caminata_tramo += minutos
            else:
                transporte += minutos
                transporte_tramo += minutos
        if not pasos:
            transporte += int(_valor(tramo, "duracion_min", 0))
        elif transporte_tramo + caminata_tramo == 0:
            transporte += int(_valor(tramo, "duracion_min", 0))
        costo += float(_valor(tramo, "costo_mxn", 0.0))
        transbordos += int(_valor(tramo, "transbordos", 0))
    return Resumen(
        sale_de_casa=_hora_primero(itinerario),
        termina=_hora_ultimo(itinerario),
        minutos_transporte=transporte,
        minutos_caminando=caminando,
        costo_total_mxn=costo,
        transbordos=transbordos,
    )


def nodo(estado: dict) -> dict:
    """Construye el Plan v1 desde los campos escritos por los nodos previos."""
    lugares = estado.get("lugares", {})
    origen = lugares["origen"]
    tareas = estado["tareas"]
    itinerario = estado["itinerario"]
    regresa = estado["regresa_a_origen"]
    regreso = origen if regresa else None
    verificacion = estado["verificacion"]
    if not isinstance(verificacion, Verificacion):
        verificacion = Verificacion.model_validate(verificacion)
    supuestos = []
    for supuesto in estado.get("supuestos", []):
        texto = humanizar(supuesto, tareas)
        if texto not in supuestos:
            supuestos.append(texto)
    avisos = [humanizar(aviso, tareas) for aviso in estado.get("avisos", [])]
    plan_b = [
        PlanB(
            si=humanizar(_valor(item, "si", ""), tareas),
            entonces=humanizar(_valor(item, "entonces", ""), tareas),
        )
        for item in estado.get("plan_b", [])
    ]
    fuentes = [
        Fuente(
            dato="rutas y horarios",
            fuente="GTFS SETRAN vía Mobility Database",
            corte="2026-12-04",
        ),
        Fuente(dato="clima", fuente="Open-Meteo", corte="pronóstico del día"),
        Fuente(
            dato="ubicaciones",
            fuente="OpenStreetMap / Nominatim",
            corte="consulta del día",
        ),
    ]
    plan = Plan(
        version=1,
        fecha=estado["fecha"],
        mensaje_original=estado["mensaje"],
        origen=origen,
        regreso=regreso,
        tareas=tareas,
        itinerario=itinerario,
        clima=estado["clima"],
        avisos=avisos,
        resumen=_resumen(itinerario),
        verificacion=verificacion,
        plan_b=plan_b,
        supuestos=supuestos,
        fuentes=fuentes,
    )
    return {"plan": plan, "notas": ["Listo: tu PDF y tu calendario"]}

"""Agente que arma los tramos y paradas en el orden elegido."""

from datetime import datetime, timedelta
from math import asin, cos, radians, sin, sqrt
from zoneinfo import ZoneInfo

from app.config import ZONA_HORARIA, modo_demo
from app.herramientas.otp import planear_viaje
from app.plan import Parada, Paso, Tramo, cargar_plan_demo


def _distancia_km(a: tuple[float, float], b: tuple[float, float]) -> float:
    """Calcula distancia geodésica aproximada entre coordenadas."""
    lat1, lon1, lat2, lon2 = map(radians, (*a, *b))
    valor = sin((lat2 - lat1) / 2) ** 2 + cos(lat1) * cos(lat2) * sin((lon2 - lon1) / 2) ** 2
    return 6371 * 2 * asin(sqrt(valor))


def _iso(valor: datetime) -> str:
    """Serializa una hora local del itinerario."""
    return valor.astimezone(ZoneInfo(ZONA_HORARIA)).isoformat(timespec="seconds")


def _tramo(origen, destino, reloj: datetime, supuestos: list[str]) -> Tramo:
    """Pide una ruta OTP o crea un tramo estimado caminando."""
    coords_a = (origen.lat, origen.lon)
    coords_b = (destino.lat, destino.lon)
    real = planear_viaje(coords_a, coords_b, reloj)
    if real is not None:
        return real.model_copy(update={"desde": origen.nombre, "hasta": destino.nombre})
    km = _distancia_km(coords_a, coords_b) * 1.3
    duracion = round(km / 4.5 * 60)
    fin = reloj + timedelta(minutes=duracion)
    supuestos.append(
        f"Sin ruta OTP de {origen.nombre} a {destino.nombre}; "
        "se estimó caminando a 4.5 km/h por distancia × 1.3."
    )
    paso = Paso(
        modo="caminar",
        ruta=None,
        sube_en=None,
        baja_en=None,
        sale=_iso(reloj),
        llega=_iso(fin),
        distancia_m=km * 1000,
        geometria="",
    )
    return Tramo(
        tipo="tramo",
        desde=origen.nombre,
        hasta=destino.nombre,
        sale=_iso(reloj),
        llega=_iso(fin),
        duracion_min=duracion,
        costo_mxn=0.0,
        transbordos=0,
        pasos=[paso],
    )


def _minuto_siguiente(momento: datetime) -> datetime:
    """Redondea hacia arriba al minuto completo."""
    if momento.second or momento.microsecond:
        return momento.replace(second=0, microsecond=0) + timedelta(minutes=1)
    return momento


def _reloj_inicial(estado, zona) -> datetime:
    """Hora desde la que se puede salir.

    Si la persona la dijo, esa. Si no y la primera vuelta del orden es una cita fija, desde
    temprano: el tramo se pide «llegar antes de» y sale lo más tarde posible. Si no, 08:00.
    """
    fecha = estado["fecha"]
    if estado.get("hora_salida"):
        return datetime.fromisoformat(f"{fecha}T{estado['hora_salida']}:00").replace(tzinfo=zona)
    tareas = {t.id: t for t in estado.get("tareas", [])}
    orden = estado.get("orden", [])
    primera = tareas.get(orden[0]) if orden else None
    hora = "05:00" if primera is not None and primera.tipo == "fija" else "08:00"
    return datetime.fromisoformat(f"{fecha}T{hora}:00").replace(tzinfo=zona)


def nodo(estado) -> dict:
    """Calcula el itinerario real alternando tramos y paradas."""
    if modo_demo():
        itinerario = cargar_plan_demo().itinerario
        return {"itinerario": itinerario, "supuestos": [], "notas": [_nota(itinerario)]}

    zona = ZoneInfo(ZONA_HORARIA)
    reloj = _reloj_inicial(estado, zona)
    tareas = {t.id: t for t in estado.get("tareas", [])}
    lugares = estado.get("lugares", {})
    actual = lugares["origen"]
    itinerario = []
    supuestos = []

    for ident in estado.get("orden", []):
        tarea = tareas[ident]
        objetivo = tarea.lugar
        if tarea.tipo == "fija" and tarea.hora_fija:
            cita = datetime.fromisoformat(tarea.hora_fija)
            llegada_objetivo = cita - timedelta(minutes=10)
            tramo = planear_viaje(
                (actual.lat, actual.lon),
                (objetivo.lat, objetivo.lon),
                llegada_objetivo,
                llegar_antes=True,
            )
            if tramo is not None and datetime.fromisoformat(tramo.sale) < reloj:
                tramo = _tramo(actual, objetivo, reloj, supuestos)
            elif tramo is not None:
                tramo = tramo.model_copy(update={"desde": actual.nombre, "hasta": objetivo.nombre})
            else:
                tramo = _tramo(actual, objetivo, reloj, supuestos)
        else:
            tramo = _tramo(actual, objetivo, reloj, supuestos)
        itinerario.append(tramo)
        llegada = datetime.fromisoformat(tramo.llega)
        inicio_parada = llegada
        if tarea.tipo == "fija" and tarea.hora_fija:
            inicio_parada = max(llegada, datetime.fromisoformat(tarea.hora_fija))
        if tarea.tipo == "flexible" and objetivo.horario:
            apertura = datetime.fromisoformat(
                f"{estado['fecha']}T{objetivo.horario.abre}:00"
            ).replace(tzinfo=zona)
            if inicio_parada < apertura:
                inicio_parada = apertura
        fin_parada = inicio_parada + timedelta(minutes=tarea.duracion_min)
        margen = 0
        if tarea.tipo == "fija" and tarea.hora_fija:
            margen = max(0, int((inicio_parada - llegada).total_seconds() // 60))
        itinerario.append(
            Parada(
                tipo="parada",
                tarea_id=ident,
                llegada=_iso(inicio_parada),
                salida=_iso(fin_parada),
                margen_min=margen,
                lugar=objetivo,
            )
        )
        # OTP recibe HH:MM: se redondea al minuto siguiente para no salir «antes».
        reloj = _minuto_siguiente(fin_parada)
        actual = objetivo

    if estado.get("regresa_a_origen"):
        regreso = _tramo(actual, lugares["origen"], reloj, supuestos)
        itinerario.append(regreso)
    return {
        "itinerario": itinerario,
        "supuestos": supuestos,
        "notas": [_nota(itinerario)],
    }


def _nota(itinerario) -> str:
    """Resume la primera salida y las rutas de transporte usadas."""
    primer_tramo = next(
        (elemento for elemento in itinerario if elemento.tipo == "tramo"), None
    )
    if primer_tramo is None:
        return "No se encontró una salida para el itinerario"
    rutas = []
    for elemento in itinerario:
        if elemento.tipo != "tramo":
            continue
        for paso in elemento.pasos:
            if paso.ruta and paso.ruta.nombre not in rutas:
                rutas.append(paso.ruta.nombre)
    hora = datetime.fromisoformat(primer_tramo.sale).strftime("%H:%M")
    if rutas:
        return f"Sales a las {hora}: " + " y luego ".join(rutas)
    return f"Sales a las {hora}"

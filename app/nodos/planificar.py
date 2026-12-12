"""Agente Planificador: optimiza el orden y propone alternativas prácticas."""

import re
from datetime import date, datetime, time, timedelta
from itertools import permutations
from zoneinfo import ZoneInfo

from pydantic import BaseModel, ConfigDict

from app import config
from app.llm import llamar_estructurado
from app.plan import PlanB, Tarea, cargar_plan_demo
from app.textos import humanizar


class RespuestaPlanB(BaseModel):
    """Respuesta estructurada del modelo para las alternativas."""

    model_config = ConfigDict(extra="forbid")
    plan_b: list[PlanB]


def _fecha_hora(texto: str) -> datetime:
    """Interpreta una hora ISO del estado."""
    return datetime.fromisoformat(texto)


def _minutos(matriz: dict, desde: str, hasta: str) -> int:
    """Obtiene una duración no negativa de la matriz de viajes."""
    try:
        return max(0, int(matriz[desde][hasta]))
    except (KeyError, TypeError, ValueError):
        return 0


def _hora_inicio(
    orden: list[str],
    tareas: dict[str, Tarea],
    matriz: dict,
    hora_dicha: str | None,
    fecha: str,
) -> datetime:
    """Calcula la salida más tardía para llegar diez minutos antes de la primera cita."""
    zona = ZoneInfo(config.ZONA_HORARIA)
    if hora_dicha:
        return datetime.combine(
            date.fromisoformat(fecha), time.fromisoformat(hora_dicha), tzinfo=zona
        )
    indice_fija = next(
        (
            indice
            for indice, ident in enumerate(orden)
            if tareas[ident].tipo == "fija" and tareas[ident].hora_fija
        ),
        None,
    )
    if indice_fija is None:
        return datetime.combine(date.fromisoformat(fecha), time(8, 0), tzinfo=zona)

    fija_id = orden[indice_fija]
    fija = _fecha_hora(tareas[fija_id].hora_fija)
    limite = fija - timedelta(minutes=10)
    siguiente = fija_id
    for ident in reversed(orden[:indice_fija]):
        tarea = tareas[ident]
        limite -= timedelta(minutes=_minutos(matriz, ident, siguiente))
        limite -= timedelta(minutes=tarea.duracion_min)
        if tarea.lugar.horario:
            abre = datetime.combine(
                limite.date(),
                datetime.strptime(tarea.lugar.horario.abre, "%H:%M").time(),
                tzinfo=limite.tzinfo,
            )
            limite = max(limite, abre)
        siguiente = ident
    return limite - timedelta(minutes=_minutos(matriz, "origen", siguiente))


def _evaluar(orden, tareas, matriz, hora_salida):
    """Simula un orden y devuelve factibilidad, costo y retraso acumulado."""
    reloj = hora_salida
    ubicacion = "origen"
    costo = 0
    retraso = 0
    factible = True
    llegadas = {}
    for tarea_id in orden:
        tarea = tareas[tarea_id]
        viaje = _minutos(matriz, ubicacion, tarea_id)
        costo += viaje
        llegada = reloj + timedelta(minutes=viaje)
        llegadas[tarea_id] = llegada
        hora_fija = _fecha_hora(tarea.hora_fija) if tarea.hora_fija else None
        if tarea.tipo == "fija" and hora_fija:
            ultima_llegada = hora_fija - timedelta(minutes=5)
            if llegada > ultima_llegada:
                retraso += int((llegada - ultima_llegada).total_seconds() // 60)
                factible = False
                inicio = max(llegada, hora_fija)
            else:
                inicio = hora_fija
                costo += int((hora_fija - llegada).total_seconds() // 60)
            horario = tarea.lugar.horario
            if horario:
                cierra = datetime.combine(
                    llegada.date(),
                    datetime.strptime(horario.cierra, "%H:%M").time(),
                    tzinfo=llegada.tzinfo,
                )
                if inicio + timedelta(minutes=tarea.duracion_min) > cierra:
                    retraso += int(
                        (inicio + timedelta(minutes=tarea.duracion_min) - cierra).total_seconds()
                        // 60
                    )
                    factible = False
        else:
            inicio = llegada
            horario = tarea.lugar.horario
            if horario:
                abre = datetime.combine(
                    llegada.date(),
                    datetime.strptime(horario.abre, "%H:%M").time(),
                    tzinfo=llegada.tzinfo,
                )
                cierra = datetime.combine(
                    llegada.date(),
                    datetime.strptime(horario.cierra, "%H:%M").time(),
                    tzinfo=llegada.tzinfo,
                )
                if inicio < abre:
                    espera = int((abre - inicio).total_seconds() // 60)
                    costo += espera
                    inicio = abre
                if inicio + timedelta(minutes=tarea.duracion_min) > cierra:
                    retraso += int(
                        (inicio + timedelta(minutes=tarea.duracion_min) - cierra).total_seconds()
                        // 60
                    )
                    factible = False
        if tarea.hora_limite:
            limite = _fecha_hora(tarea.hora_limite)
            fin = inicio + timedelta(minutes=tarea.duracion_min)
            if fin > limite:
                retraso += int((fin - limite).total_seconds() // 60)
                factible = False
        reloj = inicio + timedelta(minutes=tarea.duracion_min)
        ubicacion = tarea_id
    return factible, costo, retraso, llegadas


def _ordenes(tareas):
    """Genera permutaciones sin alterar el orden relativo de las citas fijas."""
    ids = [t.id for t in tareas]
    fijas = [
        t.id
        for t in sorted(
            (t for t in tareas if t.tipo == "fija"),
            key=lambda t: _fecha_hora(t.hora_fija),
        )
    ]
    for orden in permutations(ids):
        orden_fijas = [tarea_id for tarea_id in orden if tarea_id in fijas]
        posiciones = {ident: indice for indice, ident in enumerate(orden)}
        dependencias_ok = all(
            tarea.despues_de is None
            or (
                tarea.despues_de in posiciones
                and posiciones[tarea.despues_de] < posiciones[tarea.id]
            )
            for tarea in tareas
        )
        if orden_fijas == fijas and dependencias_ok:
            yield list(orden)


def nodo(estado: dict) -> dict:
    """Elige el mejor orden y genera planes B concretos."""
    if config.modo_demo():
        plan = cargar_plan_demo()
        return {
            "orden": [t.id for t in plan.tareas],
            "plan_b": plan.plan_b,
            "supuestos": [],
            "notas": ["Orden: " + " → ".join(t.lugar.nombre for t in plan.tareas)],
        }

    tareas_lista = [Tarea.model_validate(t) for t in estado.get("tareas", [])]
    dependencias = {
        pendiente.id: pendiente.despues_de for pendiente in estado.get("pendientes", [])
    }
    tareas_lista = [
        tarea.model_copy(
            update={
                "despues_de": dependencias.get(tarea.id, tarea.despues_de),
            }
        )
        for tarea in tareas_lista
    ]
    tareas = {t.id: t for t in tareas_lista}
    matriz = estado.get("matriz", {})
    zona_hora = estado.get("hora_salida", "08:00")
    fecha = estado.get("fecha", datetime.now().date().isoformat())
    verificacion = estado.get("verificacion")
    problemas = getattr(verificacion, "problemas", None)
    if isinstance(verificacion, dict):
        problemas = verificacion.get("problemas", [])
    orden_anterior = estado.get("orden") if estado.get("intentos", 0) >= 1 and problemas else None
    candidatos = []
    for orden in _ordenes(tareas_lista):
        if orden_anterior and orden == orden_anterior:
            continue
        hora_salida = _hora_inicio(orden, tareas, matriz, zona_hora, fecha)
        factible, costo, retraso, llegadas = _evaluar(orden, tareas, matriz, hora_salida)
        candidatos.append((factible, costo, retraso, orden, llegadas, hora_salida))
    sin_alternativa = False
    if not candidatos and orden_anterior:
        # Las condiciones (citas, «después de») solo permiten el orden anterior: se conserva.
        sin_alternativa = True
        hora_salida = _hora_inicio(orden_anterior, tareas, matriz, zona_hora, fecha)
        factible, costo, retraso, llegadas = _evaluar(orden_anterior, tareas, matriz, hora_salida)
        candidatos.append((factible, costo, retraso, orden_anterior, llegadas, hora_salida))
    if not candidatos:
        hora_salida = _hora_inicio([], tareas, matriz, zona_hora, fecha)
        candidatos.append((True, 0, 0, [], {}, hora_salida))
    factibles = [c for c in candidatos if c[0]]
    orden_mencion = {t.id: indice for indice, t in enumerate(tareas_lista)}
    if factibles:
        menor_costo = min(c[1] for c in factibles)
        cercanos = [c for c in factibles if c[1] <= menor_costo + 5]
        elegidos = min(
            cercanos,
            key=lambda c: tuple(orden_mencion[i] for i in c[3]),
        )
    else:
        elegidos = min(candidatos, key=lambda c: (c[2], c[1]))
    supuestos = []
    if not factibles:
        supuestos.append(
            "Ningún orden cumple todos los horarios; se eligió el de menor retraso estimado."
        )

    orden = elegidos[3]
    hora_salida = elegidos[5]
    fijas_con_margen = []
    reloj = hora_salida
    ubicacion = "origen"
    for tarea_id in orden:
        tarea = tareas[tarea_id]
        llegada = reloj + timedelta(minutes=_minutos(matriz, ubicacion, tarea_id))
        if tarea.tipo == "fija" and tarea.hora_fija:
            fija = _fecha_hora(tarea.hora_fija)
            fijas_con_margen.append((int((fija - llegada).total_seconds() // 60), tarea))
            reloj = max(llegada, fija) + timedelta(minutes=tarea.duracion_min)
        else:
            reloj = llegada + timedelta(minutes=tarea.duracion_min)
        ubicacion = tarea_id
    fijas_con_margen.sort(key=lambda par: par[0])
    fija_critica = fijas_con_margen[0][1] if fijas_con_margen else None
    flexibles = [t for t in tareas_lista if t.tipo == "flexible"]
    ultimo_flexible = next(
        (tareas[i] for i in reversed(orden) if tareas[i].tipo == "flexible"),
        flexibles[-1] if flexibles else None,
    )
    system = (
        "Eres un asistente de planeación. Propón uno o dos planes B concretos y breves "
        "para el orden de vueltas dado, centrados en qué hacer si se retrasa una cita."
    )

    def nombre_publico(tarea):
        nombre = tarea.lugar.nombre
        if re.search(r"\bt\d+\b", nombre, re.IGNORECASE):
            nombre = tarea.descripcion
        return re.sub(r"\bt\d+\b", "esta vuelta", nombre, flags=re.IGNORECASE)

    nombres = {t.id: nombre_publico(t) for t in tareas_lista}
    usuario = "Orden: " + " → ".join(nombres[i] for i in orden)
    usuario += ". Lugares y vueltas: " + "; ".join(
        f"{nombre_publico(t)}: "
        + re.sub(r"\bt\d+\b", "esta vuelta", t.descripcion, flags=re.IGNORECASE)
        for t in tareas_lista
    )
    try:
        respuesta = llamar_estructurado(system, usuario, RespuestaPlanB)
        plan_b = respuesta.plan_b[:2]
        if not plan_b:
            raise ValueError("La respuesta no incluyó alternativas")
    except Exception:
        if fija_critica and ultimo_flexible:
            plan_b = [
                PlanB(
                    si=f"Te retrasas en {fija_critica.descripcion}",
                    entonces=(f"Deja «{nombre_publico(ultimo_flexible)}» para otro día."),
                )
            ]
        else:
            plan_b = []

    def descripcion_id(match):
        ident = match.group(0)
        return tareas[ident].descripcion if ident in tareas else ident

    plan_b = [
        PlanB(
            si=re.sub(
                r"\bt\d+\b",
                "esa vuelta",
                re.sub(r"\bt\d+\b", descripcion_id, item.si),
            ),
            entonces=re.sub(
                r"\bt\d+\b",
                "esa vuelta",
                re.sub(r"\bt\d+\b", descripcion_id, item.entonces),
            ),
        )
        for item in plan_b
    ]
    nombres_orden = " → ".join(nombre_publico(tareas[i]) for i in orden)
    notas = [f"Orden: {nombres_orden}"] if orden else []
    if orden_anterior and orden != orden_anterior:
        notas.append("Probé otro orden porque el anterior presentó un problema.")
    if sin_alternativa:
        notas.append("No hay otro orden que respete tus citas y lo que va después de qué.")
    supuestos = [humanizar(texto, list(tareas.values())) for texto in supuestos]
    return {
        "orden": orden,
        "plan_b": plan_b,
        "supuestos": supuestos,
        "notas": notas,
        # Mismo orden que ya se ruteó y verificó: volver a rutear daría lo mismo.
        "sin_cambio": sin_alternativa,
    }

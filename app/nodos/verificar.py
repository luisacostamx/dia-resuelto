"""Agente Verificador; en la versión real usará solo código."""

from datetime import datetime, timedelta

from app.config import modo_demo
from app.plan import Problema, Verificacion, cargar_plan_demo


def _nota(estado, problemas, tareas) -> str:
    """Explica a la persona el resultado más relevante de la revisión."""
    no_encontrado = next(
        (p for p in problemas if p.tipo == "lugar_no_encontrado"), None
    )
    if no_encontrado:
        lugar = next(
            (
                tarea.lugar.nombre
                for tarea in tareas.values()
                if tarea.lugar.fuente == "supuesto"
            ),
            estado.get("lugares", {}).get("origen").nombre
            if estado.get("lugares", {}).get("origen")
            else "el origen",
        )
        return f"Me falta la dirección de {lugar}"
    tarde = next((p for p in problemas if p.tipo == "llega_tarde"), None)
    if tarde:
        return f"Ojo: {tarde.detalle}, lo regreso al Planificador"
    fija = next((t for t in tareas.values() if t.tipo == "fija" and t.hora_fija), None)
    if fija:
        llegada = next(
            (
                elemento.llegada
                for elemento in estado.get("itinerario", [])
                if elemento.tipo == "parada" and elemento.tarea_id == fija.id
            ),
            None,
        )
        minutos = 0
        if llegada:
            minutos = max(
                0,
                int(
                    (
                        datetime.fromisoformat(fija.hora_fija)
                        - datetime.fromisoformat(llegada)
                    ).total_seconds()
                    // 60
                ),
            )
        return f"Todo cuadra: llegas {minutos} min antes a tu cita en {fija.lugar.nombre}"
    return "Todo cuadra con tus vueltas"


def _fecha(s):
    return datetime.fromisoformat(s)


def nodo(estado) -> dict:
    """Comprueba citas fijas, horario de apertura y secuencia temporal."""
    plan = cargar_plan_demo()
    if modo_demo():
        tareas_demo = {t.id: t for t in plan.tareas}
        return {
            "verificacion": plan.verificacion,
            "intentos": estado.get("intentos", 0) + 1,
            "notas": [_nota(estado, plan.verificacion.problemas, tareas_demo)],
        }
    tareas = {t.id: t for t in estado.get("tareas", plan.tareas)}
    problemas = []
    origen = estado.get("lugares", {}).get("origen")
    origen_texto = estado.get("origen_texto", "").strip().casefold()
    if (
        origen
        and origen.fuente == "supuesto"
        and origen_texto not in {"mi casa", "casa", "mi domicilio"}
    ):
        problemas.append(
            Problema(tipo="lugar_no_encontrado", detalle=f"No se ubicó el origen: {origen.nombre}")
        )
    for tarea in tareas.values():
        if tarea.lugar.fuente == "supuesto":
            problemas.append(
                Problema(
                    tipo="lugar_no_encontrado",
                    detalle=f"No se ubicó el lugar de {tarea.descripcion}: {tarea.lugar.nombre}",
                )
            )
    ultimo = None
    for elemento in estado.get("itinerario", plan.itinerario):
        if elemento.tipo == "tramo":
            inicio, fin = _fecha(elemento.sale), _fecha(elemento.llega)
        else:
            inicio, fin = _fecha(elemento.llegada), _fecha(elemento.salida)
            tarea = tareas.get(elemento.tarea_id)
            if (
                tarea
                and tarea.tipo == "fija"
                and tarea.hora_fija
                and inicio > _fecha(tarea.hora_fija)
            ):
                problemas.append(
                    Problema(tipo="llega_tarde", detalle=f"Llegada tardía a {tarea.descripcion}")
                )
            horario = elemento.lugar.horario
            if horario and (
                inicio.strftime("%H:%M") < horario.abre or fin.strftime("%H:%M") > horario.cierra
            ):
                problemas.append(
                    Problema(tipo="cerrado", detalle=f"Lugar cerrado: {elemento.lugar.nombre}")
                )
        # Tolerancia de 1 min: OTP trabaja en minutos y nuestro reloj trae segundos.
        if ultimo is not None and inicio < ultimo - timedelta(minutes=1):
            problemas.append(
                Problema(
                    tipo="ruta_inexistente", detalle="Las horas del itinerario no son crecientes"
                )
            )
        ultimo = fin
    verificacion = Verificacion(ok=not problemas, problemas=problemas)
    return {
        "verificacion": verificacion,
        "intentos": estado.get("intentos", 0) + 1,
        "notas": [_nota(estado, problemas, tareas)],
    }

"""Agente Verificador; en la versión real usará solo código."""

from datetime import datetime, timedelta

from app.plan import Problema, Verificacion, cargar_plan_demo


def _fecha(s):
    return datetime.fromisoformat(s)


def nodo(estado) -> dict:
    """Comprueba citas fijas, horario de apertura y secuencia temporal."""
    plan = cargar_plan_demo()
    tareas = {t.id: t for t in estado.get("tareas", plan.tareas)}
    problemas = []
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
    return {"verificacion": verificacion, "intentos": estado.get("intentos", 0) + 1}

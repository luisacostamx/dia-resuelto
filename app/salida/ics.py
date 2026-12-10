"""Calendario ICS sencillo con eventos de salidas y paradas."""

from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from icalendar import Alarm, Calendar, Event

ZONA = ZoneInfo("America/Mexico_City")


def generar_ics(plan, ruta):
    cal = Calendar()
    cal.add("prodid", "-//Dia resuelto//MX")
    cal.add("version", "2.0")
    for i, paso in enumerate(plan.itinerario):
        evento = Event()
        if paso.tipo == "tramo":
            inicio = datetime.fromisoformat(paso.sale).astimezone(ZONA)
            evento.add("summary", f"Sal: {paso.desde} → {paso.hasta}")
            evento.add("dtstart", inicio)
            evento.add("dtend", datetime.fromisoformat(paso.llega).astimezone(ZONA))
            alarma = Alarm()
            alarma.add("action", "DISPLAY")
            alarma.add("description", "Salida en 10 minutos")
            alarma.add("trigger", timedelta(minutes=-10))
            evento.add_component(alarma)
        else:
            evento.add("summary", f"{paso.lugar.nombre} · {paso.tarea_id}")
            evento.add("dtstart", datetime.fromisoformat(paso.llegada).astimezone(ZONA))
            evento.add("dtend", datetime.fromisoformat(paso.salida).astimezone(ZONA))
        evento.add("uid", f"dia-resuelto-{i}@local")
        cal.add_component(evento)
    with open(ruta, "wb") as f:
        f.write(cal.to_ical())

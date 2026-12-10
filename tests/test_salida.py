from icalendar import Calendar

from app.plan import cargar_plan_demo
from app.salida.ics import generar_ics
from app.salida.pdf import generar_pdf


def test_archivos(tmp_path):
    p = cargar_plan_demo()
    pdf = tmp_path / "dia.pdf"
    ics = tmp_path / "dia.ics"
    generar_pdf(p, pdf)
    generar_ics(p, ics)
    assert pdf.stat().st_size > 0
    cal = Calendar.from_ical(ics.read_bytes())
    assert len([c for c in cal.walk() if c.name == "VEVENT"]) == len(p.itinerario)

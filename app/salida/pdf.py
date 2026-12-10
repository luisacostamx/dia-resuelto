"""PDF sencillo, pensado para ser ampliado."""

from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas


def generar_pdf(plan, ruta):
    c = canvas.Canvas(str(ruta), pagesize=letter)
    y = 750

    def linea(texto):
        nonlocal y
        if y < 55:
            c.showPage()
            y = 750
        c.drawString(45, y, str(texto)[:110])
        y -= 18

    linea("Día resuelto")
    linea(
        f"Resumen: {plan.resumen.minutos_transporte} min de transporte, "
        f"${plan.resumen.costo_total_mxn} MXN"
    )
    for aviso in plan.avisos:
        linea(f"Aviso: {aviso}")
    for paso in plan.itinerario:
        if paso.tipo == "tramo":
            linea(f"{paso.sale} · {paso.desde} → {paso.hasta} ({paso.duracion_min} min)")
        else:
            linea(f"{paso.llegada} · Parada: {paso.lugar.nombre} · {paso.tarea_id}")
    linea("Supuestos")
    for s in plan.supuestos:
        linea(s)
    linea("Fuentes")
    for f in plan.fuentes:
        linea(f"{f.dato}: {f.fuente} ({f.corte})")
    c.save()

"""PDF del día: se genera con planes de ejemplo y reales, y sus piezas funcionan."""

import json
from pathlib import Path

from app.plan import Plan, cargar_plan_demo
from app.salida.pdf import decodificar_polilinea, fecha_larga, generar_pdf, hora

DEMO_REAL = Path(__file__).resolve().parents[1] / "app" / "static" / "demo" / "plan.json"


def test_polilinea_ejemplo_de_google():
    puntos = decodificar_polilinea("_p~iF~ps|U_ulLnnqC_mqNvxq`@")
    assert puntos == [(38.5, -120.2), (40.7, -120.95), (43.252, -126.453)]
    assert decodificar_polilinea("") == []


def test_formato():
    assert hora("2026-12-11T09:04:39-06:00") == "9:04 a. m."
    assert hora("2026-12-11T12:44:00-06:00") == "12:44 p. m."
    assert hora("2026-12-11T00:05:00-06:00") == "12:05 a. m."
    assert fecha_larga("2026-12-11") == "viernes 11 de diciembre"


def test_pdf_con_plan_real(tmp_path):
    plan = Plan.model_validate(json.loads(DEMO_REAL.read_text("utf-8")))
    salida = tmp_path / "dia.pdf"
    generar_pdf(plan, salida)
    datos = salida.read_bytes()
    assert datos.startswith(b"%PDF")
    assert datos.count(b"/Type /Page\n") + datos.count(b"/Type /Page ") >= 2


def test_pdf_con_plan_minimo_y_problemas(tmp_path):
    plan = cargar_plan_demo()
    plan = plan.model_copy(
        update={
            "clima": [],
            "plan_b": [],
            "verificacion": {
                "ok": False,
                "problemas": [{"tipo": "llega_tarde", "detalle": "Llegas 5 min tarde"}],
            },
        }
    )
    plan = Plan.model_validate(plan.model_dump())
    salida = tmp_path / "dia.pdf"
    generar_pdf(plan, salida)
    assert salida.stat().st_size > 1000


def test_pdf_con_enlaces_tocables(tmp_path):
    """Cada parada, tramo y lugar del PDF es un enlace que abre Google Maps."""
    plan = Plan.model_validate(json.loads(DEMO_REAL.read_text(encoding="utf-8")))
    salida = tmp_path / "dia.pdf"
    generar_pdf(plan, salida)
    datos = salida.read_bytes()
    assert datos.count(b"/URI (https://www.google.com/maps/") >= 10
    assert b"travelmode=transit" in datos and b"travelmode=walking" in datos


def test_lugar_no_encontrado_se_busca_en_maps():
    """Un lugar «supuesto» se busca en Google Maps en vez de mandar a un punto falso."""
    from app.salida.pdf import buscar_lugar, es_supuesto

    plan = Plan.model_validate(json.loads(DEMO_REAL.read_text(encoding="utf-8")))
    casa = plan.origen
    farmacia = casa.model_copy(update={"nombre": "farmacia", "fuente": "supuesto"})
    assert es_supuesto(farmacia) and not es_supuesto(casa)
    url = buscar_lugar(farmacia, casa)
    assert "farmacia%20cerca%20de%20colonia%20Santa%20Tere" in url and "query=20." not in url

"""La web para celular: páginas, instalación como app y modo demo."""

import json
from pathlib import Path

from fastapi.testclient import TestClient

from app.main import app
from app.plan import Plan

STATIC = Path(__file__).resolve().parents[1] / "app" / "static"
c = TestClient(app)


def test_paginas():
    inicio = c.get("/")
    assert inicio.status_code == 200
    assert "¿Qué tienes que hacer mañana?" in inicio.text
    assert 'rel="manifest"' in inicio.text
    assert c.get("/traza/demo").status_code == 200
    for ruta in ("/static/estilos.css", "/static/inicio.js", "/static/traza.js"):
        assert c.get(ruta).status_code == 200


def test_instalable():
    m = c.get("/manifest.webmanifest")
    assert m.status_code == 200
    assert m.headers["content-type"].startswith("application/manifest+json")
    datos = m.json()
    assert datos["display"] == "standalone"
    assert datos["share_target"]["params"]["text"] == "text"
    for icono in datos["icons"]:
        assert c.get(icono["src"]).status_code == 200
    assert c.get("/sw.js").status_code == 200
    assert c.get("/static/iconos/apple-touch-icon.png").status_code == 200


def test_demo_valida_contra_el_contrato():
    plan = Plan.model_validate(json.loads((STATIC / "demo" / "plan.json").read_text("utf-8")))
    assert any(i.tipo == "tramo" for i in plan.itinerario)
    eventos = json.loads((STATIC / "demo" / "eventos.json").read_text("utf-8"))
    nodos = {e["nodo"] for e in eventos}
    assert {"interpretar", "ubicar", "clima", "planificar", "rutear", "verificar", "armar"} <= nodos
    for archivo in ("dia.pdf", "dia.ics"):
        assert (STATIC / "demo" / archivo).stat().st_size > 0


def test_portada():
    """Landing: héroe, por qué existe, los 3 entregables, límites, la herramienta e instalar."""
    texto = c.get("/").text
    frases = (
        "Tu día, resuelto",
        'id="herramienta"',
        "Llévala en tu celular",
        "excepto transporte público o vuelo",
        "Lo que te llevas",
        "Lo que todavía no hace",
    )
    for frase in frases:
        assert frase in texto
    for imagen in ("pdf-resumen.jpg", "deska.jpg"):
        assert f"/static/portada/{imagen}" in texto
        assert c.get(f"/static/portada/{imagen}").status_code == 200


def test_recorrido_y_tema():
    """La portada trae el recorrido por Guadalajara y el botón claro/oscuro."""
    pagina = c.get("/").text
    assert 'id="recorrido"' in pagina
    assert "/static/recorrido.js" in pagina
    assert "/static/tema.js" in pagina
    viaje = c.get("/static/portada/viaje.json").json()
    assert len(viaje["tramos"]) == 13
    assert {t["modo"] for t in viaje["tramos"]} == {"caminar", "camion", "tren"}
    assert all(t["d"].startswith("M") for t in viaje["tramos"])
    assert "OpenStreetMap" in viaje["creditos"]
    assert "verificador" in pagina and "Tu día, listo" in pagina
    assert viaje["mensaje"].startswith("Mañana")
    assert c.get("/static/portada/qr-app.svg").status_code == 200
    for js in ("recorrido.js", "tema.js", "portada.js"):
        assert c.get(f"/static/{js}").status_code == 200


def test_resultado_en_linea():
    """El resultado lleva primero a Google Maps y a compartir; el PDF es el respaldo."""
    pagina = c.get("/traza/demo").text
    assert 'id="ir-primera"' in pagina and 'id="compartir"' in pagina
    assert pagina.index('id="ir-primera"') < pagina.index('id="pdf"')
    assert "¿Mañana sin datos?" in pagina
    js = c.get("/static/traza.js").text
    assert "travelmode=transit" in js and "navigator.share" in js
    portada = c.get("/").text
    assert "Tu día en el celular" in portada and "¿Mañana sin datos?" in portada


def test_traza_con_estilo_de_portada():
    """La pantalla de agentes y resultado va de noche como la portada y trae el mapa del día."""
    pagina = c.get("/traza/demo").text
    assert "pagina-noche" in pagina and 'id="mapa-dia"' in pagina and 'id="ver-agentes"' in pagina
    js = c.get("/static/traza.js").text
    assert "viaje.json" in js and "decodificar" in js


def test_ajustar_mi_dia():
    """El resultado trae la barra «Ajustar mi día»: cambio sobre el plan, qué cambió y Deshacer."""
    pagina = c.get("/traza/demo").text
    assert 'id="ajustar"' in pagina and 'id="ajuste"' in pagina and 'id="cambios"' in pagina
    assert "Quitar una vuelta" in pagina and "Agregar una vuelta" in pagina
    js = c.get("/static/traza.js").text
    assert "Cambio de última hora: " in js and "function deshacer" in js
    assert "function diferencias" in js
    css = c.get("/static/estilos.css").text
    assert ".ajustar {" in css and ".cambios {" in css

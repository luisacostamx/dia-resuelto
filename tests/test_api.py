from fastapi.testclient import TestClient

from app.main import app


def test_api(tmp_path, monkeypatch):
    import app.main as m

    recibido = {}

    def fake(mensaje, al_evento=None, origen=None, id_=None):
        recibido["origen"] = origen

        from app.plan import cargar_plan_demo
        from app.salida.ics import generar_ics
        from app.salida.pdf import generar_pdf

        p = cargar_plan_demo()
        if al_evento:
            al_evento("ubicar", "ok", 0.01, nota="Encontré UNIAT")
        d = tmp_path / "out"
        d.mkdir(exist_ok=True)
        (d / "plan.json").write_text(p.model_dump_json())
        generar_pdf(p, d / "dia.pdf")
        generar_ics(p, d / "dia.ics")
        return p, d

    monkeypatch.setattr(m, "planear", fake)
    c = TestClient(app)
    r = c.post("/api/planear", json={"mensaje": "hola", "origen": "Av. Patria 1000"})
    id_ = r.json()["id"]
    import time

    for _ in range(100):
        data = c.get(f"/api/planes/{id_}").json()
        if data["estado"] != "corriendo":
            break
        time.sleep(0.01)
    assert data["estado"] == "listo"
    assert recibido["origen"] == "Av. Patria 1000"
    assert data["eventos"][0]["nota"] == "Encontré UNIAT"
    for n in ("plan.json", "dia.pdf", "dia.ics"):
        assert c.get(f"/api/planes/{id_}/{n}").status_code == 200
    assert c.post("/api/planear", json={"mensaje": " "}).status_code == 422


def test_plan_guardado_sobrevive_reinicio(tmp_path, monkeypatch):
    """Un link compartido funciona aunque el servidor se haya reiniciado."""
    import app.main as m

    carpeta = tmp_path / "salidas" / "abcdef123456"
    carpeta.mkdir(parents=True)
    (carpeta / "plan.json").write_text("{}", encoding="utf-8")
    (carpeta / "dia.ics").write_text("BEGIN:VCALENDAR", encoding="utf-8")
    (carpeta / "eventos.json").write_text('[{"nodo": "armar", "nota": "Listo"}]', encoding="utf-8")
    monkeypatch.setattr(m, "ROOT", tmp_path)
    c = TestClient(app)
    data = c.get("/api/planes/abcdef123456").json()
    assert data["estado"] == "listo"
    assert data["eventos"][0]["nota"] == "Listo"
    ics = c.get("/api/planes/abcdef123456/dia.ics")
    assert ics.status_code == 200
    assert ics.headers["content-type"].startswith("text/calendar")
    assert 'filename="dia-resuelto-abcdef123456.ics"' in ics.headers["content-disposition"]
    assert ics.headers["content-disposition"].startswith("inline")
    assert c.get("/api/planes/..%2Fetc").status_code == 404


def test_error_sin_vueltas_explica_que_escribir():
    import app.main as m

    texto = m._error_legible("SIN_VUELTAS")
    assert "No encontré vueltas" in texto

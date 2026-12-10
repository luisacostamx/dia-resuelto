from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import pytest

from app.grafo.tipos import Interpretacion, Pendiente


def _pendiente(id_, tipo="flexible", hora=None):
    return Pendiente(
        id=id_,
        descripcion=f"Vuelta {id_}",
        tipo=tipo,
        hora_fija=hora,
        duracion_min=30,
        lugar_texto="el lugar que dijo",
        categoria="otro",
        que_llevar=[],
    )


def _interpretacion(pendientes):
    return Interpretacion(
        fecha="2026-12-11",
        hora_salida="08:00",
        origen_texto="mi casa",
        regresa_a_origen=True,
        pendientes=pendientes,
        supuestos=[],
    )


def test_interpretar_limita_a_seis_y_normaliza_ids(monkeypatch):
    import app.nodos.interpretar as interpretar

    monkeypatch.setenv("MODO_DEMO", "0")
    pendientes = [_pendiente("duplicado") for _ in range(7)]
    monkeypatch.setattr(
        interpretar,
        "llamar_estructurado",
        lambda *args: _interpretacion(pendientes),
    )
    out = interpretar.nodo({"mensaje": "muchas vueltas"})
    assert [p.id for p in out["pendientes"]] == [f"t{i}" for i in range(1, 7)]
    assert len(out["supuestos"]) == 7


def test_interpretar_rechaza_hora_fija_invalida(monkeypatch):
    import app.nodos.interpretar as interpretar

    monkeypatch.setenv("MODO_DEMO", "0")
    resultado = _interpretacion([_pendiente("t1", "fija", "25:71")])
    monkeypatch.setattr(interpretar, "llamar_estructurado", lambda *args: resultado)
    with pytest.raises(ValueError, match="Hora inválida"):
        interpretar.nodo({"mensaje": "cita"})


def test_interpretar_corrige_ids_repetidos(monkeypatch):
    import app.nodos.interpretar as interpretar

    monkeypatch.setenv("MODO_DEMO", "0")
    resultado = _interpretacion([_pendiente("t1"), _pendiente("t1")])
    monkeypatch.setattr(interpretar, "llamar_estructurado", lambda *args: resultado)
    out = interpretar.nodo({"mensaje": "dos vueltas"})
    assert [p.id for p in out["pendientes"]] == ["t1", "t2"]
    assert any("se normalizó a t2" in texto for texto in out["supuestos"])


def test_interpretar_incluye_fechas_locales_en_prompt(monkeypatch):
    import app.nodos.interpretar as interpretar

    monkeypatch.setenv("MODO_DEMO", "0")
    hoy = datetime.now(ZoneInfo("America/Mexico_City")).date()
    capturado = {}

    def fake(system, usuario, modelo):
        capturado["usuario"] = usuario
        return _interpretacion([])

    monkeypatch.setattr(interpretar, "llamar_estructurado", fake)
    interpretar.nodo({"mensaje": "mañana"})
    assert hoy.isoformat() in capturado["usuario"]
    assert (hoy + timedelta(days=1)).isoformat() in capturado["usuario"]

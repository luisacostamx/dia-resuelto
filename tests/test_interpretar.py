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
        nombre_lugar="el lugar que dijo",
        lugar_texto="el lugar que dijo",
        generico=False,
        hora_limite=None,
        categoria="otro",
        que_llevar=[],
        despues_de=None,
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


def test_interpretar_dependencia_y_duracion_de_evento(monkeypatch):
    import app.nodos.interpretar as interpretar

    monkeypatch.setenv("MODO_DEMO", "0")
    evento = _pendiente("t1", "fija", "13:00").model_copy(
        update={"categoria": "evento", "duracion_min": 300}
    )
    posterior = _pendiente("t2").model_copy(update={"despues_de": "t1"})
    resultado = _interpretacion([evento, posterior]).model_copy(
        update={"supuestos": ["Estimé 300 min; indica a qué hora sales."]}
    )
    capturado = {}

    def fake(system, usuario, modelo):
        capturado["system"] = system
        return resultado

    monkeypatch.setattr(interpretar, "llamar_estructurado", fake)
    salida = interpretar.nodo({"mensaje": "Después del evento voy a casa"})
    assert salida["pendientes"][1].despues_de == "t1"
    assert salida["pendientes"][0].duracion_min == 300
    assert "hackatón o jornada" in capturado["system"]

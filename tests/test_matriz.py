"""Pruebas del nodo de matriz con servicios simulados."""

from datetime import datetime

from app.grafo.tipos import Pendiente
from app.nodos import matriz
from app.plan import Lugar, Tramo


def _pendiente(ident, hora=None, limite=None):
    return Pendiente(
        id=ident,
        descripcion="Vuelta",
        tipo="fija" if hora else "flexible",
        hora_fija=hora,
        duracion_min=20,
        nombre_lugar="Lugar",
        lugar_texto="Lugar",
        generico=False,
        categoria="otro",
        que_llevar=[],
        despues_de=None,
        hora_limite=limite,
    )


def _lugar(nombre):
    return Lugar(
        nombre=nombre,
        direccion="",
        lat=20.6,
        lon=-103.4,
        fuente="nominatim",
        horario=None,
    )


def test_copia_dependencia_limite_y_hora_referencia(monkeypatch):
    monkeypatch.setenv("MODO_DEMO", "0")
    referencias = []

    def ruta(desde, hasta, cuando):
        referencias.append(cuando)
        return Tramo(
            tipo="tramo",
            desde="A",
            hasta="B",
            sale=cuando.isoformat(),
            llega=cuando.isoformat(),
            duracion_min=0,
            costo_mxn=0,
            transbordos=0,
            pasos=[],
        )

    monkeypatch.setattr(matriz, "planear_viaje", ruta)
    pendientes = [
        _pendiente("t1", "10:00"),
        _pendiente("t2", limite="12:00").model_copy(update={"despues_de": "t1"}),
    ]
    salida = matriz.nodo(
        {
            "fecha": "2026-12-11",
            "hora_salida": None,
            "pendientes": pendientes,
            "lugares": {
                "origen": _lugar("Casa"),
                "t1": _lugar("Clínica"),
                "t2": _lugar("Mercado"),
            },
        }
    )
    tareas = {t.id: t for t in salida["tareas"]}
    assert tareas["t2"].despues_de == "t1"
    assert tareas["t2"].hora_limite.endswith("T12:00:00-06:00")
    assert referencias[0] == datetime.fromisoformat("2026-12-11T09:00:00-06:00")
    assert salida["notas"] == ["Calculé 6 trayectos en transporte público entre tus lugares."]


def test_omite_lugar_no_ubicado_sin_fallar(monkeypatch):
    monkeypatch.setenv("MODO_DEMO", "0")
    monkeypatch.setattr(matriz, "planear_viaje", lambda *args: None)
    salida = matriz.nodo(
        {
            "fecha": "2026-12-11",
            "hora_salida": None,
            "pendientes": [_pendiente("t1")],
            "lugares": {"origen": _lugar("Casa")},
        }
    )
    assert len(salida["tareas"]) == 1
    assert salida["matriz"] == {"origen": {"origen": 0}}

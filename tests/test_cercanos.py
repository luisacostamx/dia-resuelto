"""Pruebas del nodo para pendientes de tipo genérico."""

from app.grafo.tipos import Pendiente
from app.nodos import cercanos
from app.plan import Lugar


def test_elige_resultado_mas_cercano_al_ancla(monkeypatch):
    monkeypatch.setenv("MODO_DEMO", "0")
    monkeypatch.delenv("GOOGLE_MAPS_API_KEY", raising=False)
    ancla = Lugar(
        nombre="Plaza del Sol",
        direccion="",
        lat=20.65,
        lon=-103.4,
        fuente="nominatim",
        horario=None,
    )
    pendiente = Pendiente(
        id="t1",
        descripcion="Comprar medicina",
        tipo="flexible",
        hora_fija=None,
        duracion_min=20,
        nombre_lugar="una farmacia",
        lugar_texto="una farmacia",
        generico=True,
        categoria="salud",
        que_llevar=[],
        despues_de=None,
        hora_limite=None,
    )
    consultas = []

    def buscar(texto, **kwargs):
        consultas.append((texto, kwargs))
        return [
            {"nombre": "Lejana", "direccion": "Av. B", "lat": 20.66, "lon": -103.4},
            {"nombre": "Cercana", "direccion": "Av. A", "lat": 20.6501, "lon": -103.4},
        ]

    monkeypatch.setattr(cercanos, "buscar", buscar)
    salida = cercanos.nodo(
        {"pendientes": [pendiente], "lugares": {"origen": ancla}}
    )
    assert salida["lugares"]["t1"].nombre == "Cercana"
    assert consultas[0][1]["bounded"] is True
    assert "Elegí «Cercana" in salida["supuestos"][0]
    assert salida["notas"] == ["Busqué una farmacia cerca de Plaza del Sol"]

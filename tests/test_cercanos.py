"""Pruebas del nodo para pendientes de tipo genérico."""

import pytest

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
    salida = cercanos.nodo({"pendientes": [pendiente], "lugares": {"origen": ancla}})
    assert salida["lugares"]["t1"].nombre == "Cercana"
    assert consultas[0][1]["bounded"] is True
    assert "Elegí «Cercana" in salida["supuestos"][0]
    assert salida["notas"] == ["Busqué una farmacia cerca de Plaza del Sol"]


def _pendiente(texto, nombre="una farmacia"):
    return Pendiente(
        id="t1",
        descripcion="Hacer una vuelta",
        tipo="flexible",
        hora_fija=None,
        duracion_min=20,
        nombre_lugar=nombre,
        lugar_texto=texto,
        generico=True,
        categoria="tienda",
        que_llevar=[],
        despues_de=None,
        hora_limite=None,
    )


def test_referencia_explicita_se_usa_como_ancla(monkeypatch):
    monkeypatch.setenv("MODO_DEMO", "0")
    monkeypatch.delenv("GOOGLE_MAPS_API_KEY", raising=False)
    consultas = []

    def buscar(texto, **kwargs):
        consultas.append((texto, kwargs))
        if texto == "Parque Rojo":
            return [{"nombre": "Parque Rojo", "direccion": "Centro", "lat": 20.67, "lon": -103.35}]
        return [{"nombre": "Farmacia", "direccion": "Cerca", "lat": 20.671, "lon": -103.35}]

    monkeypatch.setattr(cercanos, "buscar", buscar)
    salida = cercanos.nodo(
        {"pendientes": [_pendiente("una farmacia cerca del Parque Rojo")], "lugares": {}}
    )
    assert consultas[0][0] == "Parque Rojo"
    assert consultas[1][0] == "farmacia"
    assert consultas[1][1]["viewbox"] == pytest.approx((-103.365, 20.685, -103.335, 20.655))
    assert salida["lugares"]["t1"].nombre == "Farmacia"


def test_supermercado_usa_sinonimo_y_caja_acotada(monkeypatch):
    monkeypatch.setenv("MODO_DEMO", "0")
    monkeypatch.delenv("GOOGLE_MAPS_API_KEY", raising=False)
    ancla = Lugar(
        nombre="Casa", direccion="", lat=20.65, lon=-103.4, fuente="supuesto", horario=None
    )
    consultas = []

    def buscar(texto, **kwargs):
        consultas.append((texto, kwargs))
        return [{"nombre": "Súper", "direccion": "Av. México", "lat": 20.65, "lon": -103.4}]

    monkeypatch.setattr(cercanos, "buscar", buscar)
    cercanos.nodo(
        {"pendientes": [_pendiente("el súper sobre Av. México")], "lugares": {"origen": ancla}}
    )
    assert consultas[0][0] == "Av. México"
    assert consultas[1][0] == "supermercado"
    assert consultas[1][1]["viewbox"] == pytest.approx((-103.415, 20.665, -103.385, 20.635))


def test_paqueteria_prueba_marcas_hasta_encontrar(monkeypatch):
    monkeypatch.setenv("MODO_DEMO", "0")
    monkeypatch.delenv("GOOGLE_MAPS_API_KEY", raising=False)
    ancla = Lugar(
        nombre="Origen", direccion="", lat=20.65, lon=-103.4, fuente="supuesto", horario=None
    )
    consultas = []

    def buscar(texto, **kwargs):
        consultas.append(texto)
        if texto == "FedEx":
            return [{"nombre": "FedEx", "direccion": "Guadalajara", "lat": 20.65, "lon": -103.4}]
        return []

    monkeypatch.setattr(cercanos, "buscar", buscar)
    salida = cercanos.nodo(
        {
            "pendientes": [_pendiente("una paquetería", "una paquetería")],
            "lugares": {"origen": ancla},
        }
    )
    assert consultas == ["paquetería", "DHL", "Estafeta", "FedEx"]
    assert salida["lugares"]["t1"].nombre == "FedEx"


def test_generico_anterior_no_ubicado_usa_origen(monkeypatch):
    monkeypatch.setenv("MODO_DEMO", "0")
    monkeypatch.delenv("GOOGLE_MAPS_API_KEY", raising=False)
    origen = Lugar(
        nombre="Casa",
        direccion="",
        lat=20.65,
        lon=-103.4,
        fuente="nominatim",
        horario=None,
    )
    pendiente_anterior = _pendiente("lugar sin encontrar", "lugar")
    pendiente_actual = _pendiente("una farmacia", "una farmacia").model_copy(update={"id": "t2"})
    consultas = []

    def buscar(texto, **kwargs):
        consultas.append(kwargs)
        return [{"nombre": "Farmacia", "direccion": "Cerca", "lat": 20.651, "lon": -103.4}]

    monkeypatch.setattr(cercanos, "buscar", buscar)
    salida = cercanos.nodo(
        {
            "pendientes": [pendiente_anterior, pendiente_actual],
            "lugares": {
                "origen": origen,
                "t1": Lugar(
                    nombre="lugar",
                    direccion="",
                    lat=20.67,
                    lon=-103.35,
                    fuente="supuesto",
                    horario=None,
                ),
            },
        }
    )
    assert consultas[0]["viewbox"] == pytest.approx((-103.415, 20.665, -103.385, 20.635))
    assert salida["lugares"]["t2"].nombre == "Farmacia"


def test_google_sin_cuota_cae_a_openstreetmap(monkeypatch):
    """Con llave de Google pero sin permiso o cuota, la farmacia sale de OpenStreetMap."""
    monkeypatch.setenv("MODO_DEMO", "0")
    monkeypatch.setenv("GOOGLE_MAPS_API_KEY", "prueba")
    monkeypatch.setattr(cercanos.google_places, "buscar", lambda *a, **k: [])

    def buscar(texto, **kwargs):
        if texto == "Hospital Civil":
            return [
                {"nombre": "Hospital Civil", "direccion": "Centro", "lat": 20.687, "lon": -103.343}
            ]
        return [
            {
                "nombre": "Farmacias Guadalajara",
                "direccion": "Pedro Loza",
                "lat": 20.689,
                "lon": -103.344,
            }
        ]

    monkeypatch.setattr(cercanos, "buscar", buscar)
    salida = cercanos.nodo(
        {"pendientes": [_pendiente("farmacia cerca del Hospital Civil")], "lugares": {}}
    )
    lugar = salida["lugares"]["t1"]
    assert lugar.nombre == "Farmacias Guadalajara"
    assert lugar.fuente == "nominatim"

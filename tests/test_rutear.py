"""Pruebas del armado del itinerario sin consultas externas."""

from datetime import datetime

from app.nodos.rutear import nodo
from app.plan import Lugar, Tarea, Tramo


def test_ruteo_fijo_flexible_y_espera_apertura(monkeypatch):
    monkeypatch.setenv("MODO_DEMO", "0")
    origen = Lugar(
        nombre="Casa",
        direccion="",
        lat=20.65,
        lon=-103.4,
        fuente="supuesto",
        horario=None,
    )
    clinica = Lugar(
        nombre="Clínica",
        direccion="",
        lat=20.66,
        lon=-103.39,
        fuente="supuesto",
        horario=None,
    )
    tienda = Lugar(
        nombre="Tienda",
        direccion="",
        lat=20.67,
        lon=-103.38,
        fuente="nominatim",
        horario={"abre": "11:00", "cierra": "20:00"},
    )
    tareas = [
        Tarea(
            id="t1",
            descripcion="Cita",
            tipo="fija",
            hora_fija="2026-12-11T10:00:00-06:00",
            duracion_min=60,
            lugar=clinica,
            que_llevar=[],
        ),
        Tarea(
            id="t2",
            descripcion="Compra",
            tipo="flexible",
            hora_fija=None,
            duracion_min=20,
            lugar=tienda,
            que_llevar=[],
        ),
    ]
    llamadas = []

    def ruta(desde, hasta, cuando, llegar_antes=False):
        llamadas.append((cuando, llegar_antes))
        if llegar_antes:
            salida = datetime.fromisoformat("2026-12-11T09:00:00-06:00")
            llegada = datetime.fromisoformat("2026-12-11T09:40:00-06:00")
        else:
            salida = cuando
            llegada = datetime.fromisoformat("2026-12-11T10:50:00-06:00")
        return Tramo(
            tipo="tramo",
            desde="",
            hasta="",
            sale=salida.isoformat(),
            llega=llegada.isoformat(),
            duracion_min=40,
            costo_mxn=9.5,
            transbordos=0,
            pasos=[],
        )

    monkeypatch.setattr("app.nodos.rutear.planear_viaje", ruta)
    resultado = nodo(
        {
            "fecha": "2026-12-11",
            "hora_salida": "08:30",
            "regresa_a_origen": False,
            "lugares": {"origen": origen},
            "tareas": tareas,
            "orden": ["t1", "t2"],
        }
    )
    items = resultado["itinerario"]
    assert [item.tipo for item in items] == ["tramo", "parada", "tramo", "parada"]
    assert items[1].llegada == "2026-12-11T10:00:00-06:00"  # la parada empieza a la hora de la cita
    assert items[1].margen_min == 20
    assert items[3].llegada == "2026-12-11T11:00:00-06:00"
    assert items[3].salida == "2026-12-11T11:20:00-06:00"
    assert llamadas[0][1] is True


def test_ruteo_cita_fija_inicia_a_hora_y_calcula_hacia_atras(monkeypatch):
    monkeypatch.setenv("MODO_DEMO", "0")
    lugar = Lugar(
        nombre="Hackatón",
        direccion="",
        lat=20.6,
        lon=-103.4,
        fuente="nominatim",
        horario=None,
    )
    tarea = Tarea(
        id="t1",
        descripcion="Hackatón",
        tipo="fija",
        hora_fija="2026-12-11T13:00:00-06:00",
        duracion_min=300,
        lugar=lugar,
        que_llevar=[],
    )
    llamadas = []

    def ruta(desde, hasta, cuando, llegar_antes=False):
        llamadas.append((cuando, llegar_antes))
        return Tramo(
            tipo="tramo",
            desde="",
            hasta="",
            sale="2026-12-11T12:00:00-06:00",
            llega="2026-12-11T12:50:00-06:00",
            duracion_min=50,
            costo_mxn=0,
            transbordos=0,
            pasos=[],
        )

    monkeypatch.setattr("app.nodos.rutear.planear_viaje", ruta)
    salida = nodo(
        {
            "fecha": "2026-12-11",
            "hora_salida": "08:30",
            "regresa_a_origen": False,
            "lugares": {"origen": lugar},
            "tareas": [tarea],
            "orden": ["t1"],
        }
    )
    parada = salida["itinerario"][1]
    assert llamadas[0][1] is True
    assert parada.llegada == "2026-12-11T13:00:00-06:00"
    assert parada.salida == "2026-12-11T18:00:00-06:00"
    assert parada.margen_min == 10

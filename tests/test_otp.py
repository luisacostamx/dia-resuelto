"""Pruebas del adaptador OpenTripPlanner sin acceso a la red."""

from datetime import datetime

import httpx

from app.herramientas.otp import planear_viaje


def _ms(hora: str) -> int:
    return int(datetime.fromisoformat(hora).timestamp() * 1000)


def _leg(modo, inicio, fin, agencia=None, route=None):
    ruta = None
    if route:
        ruta = {
            "shortName": None if route == "C123-V1" else route,
            "longName": "C123-V1" if route == "C123-V1" else route,
            "color": "E4002B",
            "agency": {"gtfsId": f"feed:{agencia}"} if agencia else None,
        }
    return {
        "mode": modo,
        "startTime": _ms(inicio),
        "endTime": _ms(fin),
        "distance": 1200,
        "from": {
            "name": "A",
            "lat": 20.65,
            "lon": -103.4,
            "stop": {"gtfsId": "f:A", "code": "A01"},
        },
        "to": {
            "name": "B",
            "lat": 20.67,
            "lon": -103.35,
            "stop": {"gtfsId": "f:B", "code": "B02"},
        },
        "route": ruta,
        "headsign": "Centro",
        "trip": {"tripHeadsign": "Centro alterno"},
        "legGeometry": {"points": "encoded"},
    }


def _itinerario(salida, llegada):
    return {
        "startTime": _ms(salida),
        "endTime": _ms(llegada),
        "duration": 2700,
        "walkDistance": 500,
        "legs": [
            _leg("WALK", "2026-12-11T08:00:00-06:00", "2026-12-11T08:05:00-06:00"),
            _leg("BUS", "2026-12-11T08:05:00-06:00", "2026-12-11T08:20:00-06:00", "MMP", "MP"),
            _leg("BUS", "2026-12-11T08:20:00-06:00", "2026-12-11T08:35:00-06:00", "X", "C123-V1"),
            _leg("WALK", "2026-12-11T08:35:00-06:00", "2026-12-11T08:45:00-06:00"),
        ],
    }


def test_convierte_pasos_costos_colores_y_horas(monkeypatch):
    monkeypatch.setenv("MODO_DEMO", "0")
    datos = {
        "data": {
            "plan": {
                "itineraries": [
                    _itinerario("2026-12-11T08:00:00-06:00", "2026-12-11T08:45:00-06:00")
                ]
            }
        }
    }

    def responder(request):
        cuerpo = request.read().decode()
        assert "arriveBy" in cuerpo
        return httpx.Response(200, json=datos)

    cliente = httpx.Client(transport=httpx.MockTransport(responder))
    tramo = planear_viaje(
        (20.65, -103.4),
        (20.67, -103.35),
        datetime.fromisoformat("2026-12-11T08:00:00-06:00"),
        client=cliente,
    )
    assert [p.modo for p in tramo.pasos] == ["caminar", "macro", "camion", "caminar"]
    assert tramo.pasos[1].ruta.color == "#E4002B"
    assert tramo.pasos[1].letrero == "Centro"
    assert tramo.pasos[1].sube_en.codigo == "A01"
    assert tramo.pasos[1].baja_en.codigo == "B02"
    assert tramo.pasos[2].ruta.corta == "C123-V1"
    assert tramo.pasos[2].ruta.nombre == "C123-V1"
    assert tramo.costo_mxn == 19.0
    assert tramo.transbordos == 1
    assert tramo.pasos[0].sale.endswith("-06:00")
    assert tramo.pasos[0].geometria == "encoded"
    cliente.close()


def test_llegar_antes_elige_salida_mas_tarde(monkeypatch):
    monkeypatch.setenv("MODO_DEMO", "0")
    temprano = _itinerario("2026-12-11T08:00:00-06:00", "2026-12-11T08:45:00-06:00")
    tarde = _itinerario("2026-12-11T08:20:00-06:00", "2026-12-11T08:55:00-06:00")
    cliente = httpx.Client(
        transport=httpx.MockTransport(
            lambda request: httpx.Response(
                200, json={"data": {"plan": {"itineraries": [temprano, tarde]}}}
            )
        )
    )
    tramo = planear_viaje(
        (20.65, -103.4),
        (20.67, -103.35),
        datetime.fromisoformat("2026-12-11T09:00:00-06:00"),
        llegar_antes=True,
        client=cliente,
    )
    assert tramo.sale == "2026-12-11T08:20:00-06:00"
    cliente.close()


def test_sin_itinerarios_devuelve_none(monkeypatch):
    monkeypatch.setenv("MODO_DEMO", "0")
    cliente = httpx.Client(
        transport=httpx.MockTransport(
            lambda request: httpx.Response(200, json={"data": {"plan": {"itineraries": []}}})
        )
    )
    assert (
        planear_viaje(
            (20.65, -103.4),
            (20.67, -103.35),
            datetime.fromisoformat("2026-12-11T09:00:00-06:00"),
            client=cliente,
        )
        is None
    )
    cliente.close()

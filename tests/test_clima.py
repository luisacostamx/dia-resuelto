import httpx

from app.nodos import clima


def _body(temps, lluvia):
    times = [f"2026-12-11T{hora:02d}:00" for hora in range(7, 22)]
    return {
        "hourly": {
            "time": times,
            "temperature_2m": temps,
            "precipitation_probability": lluvia,
            "weather_code": [61] * len(times),
        }
    }


def test_avisos_clima_con_mock_transport(monkeypatch):
    monkeypatch.setenv("MODO_DEMO", "0")
    cuerpo = _body([8, 15, 29, 31] + [20] * 11, [0, 0, 40, 75] + [0] * 11)
    cliente = httpx.Client(
        transport=httpx.MockTransport(lambda request: httpx.Response(200, json=cuerpo))
    )
    monkeypatch.setattr(
        "app.herramientas.openmeteo.httpx.Client",
        lambda **kwargs: cliente,
    )
    salida = clima.nodo({"fecha": "2026-12-11"})
    cliente.close()
    assert len(salida["clima"]) == 15
    assert any("paraguas" in aviso and "75 %" in aviso for aviso in salida["avisos"])
    assert any("Hará calor (31 °C)" in aviso for aviso in salida["avisos"])
    assert any("hace frío (8 °C)" in aviso for aviso in salida["avisos"])


def test_clima_falla_de_api(monkeypatch):
    monkeypatch.setenv("MODO_DEMO", "0")
    llamadas = []

    def fallar(*args, **kwargs):
        llamadas.append(1)
        raise httpx.ConnectError("sin red")

    monkeypatch.setattr(clima, "pronostico", fallar)
    salida = clima.nodo({"fecha": "2026-12-11"})
    assert llamadas == [1, 1, 1]
    salida.pop("notas", None)  # la nota se prueba aparte
    assert salida == {
        "clima": [],
        "avisos": ["No encontré pronóstico del clima para esa fecha."],
    }

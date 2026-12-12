"""Pruebas de orden de resultados de Nominatim."""

import httpx

from app.herramientas import nominatim


def test_prioriza_homonimo_cercano_a_zmg(tmp_path, monkeypatch):
    monkeypatch.setattr(nominatim, "_CACHE", tmp_path / "cache.json")
    monkeypatch.setattr(nominatim, "_ULTIMA_PETICION", 0.0)
    monkeypatch.setattr(nominatim.time, "monotonic", lambda: 100.0)
    monkeypatch.setattr(nominatim.time, "sleep", lambda _: None)

    def responder(_request):
        return httpx.Response(
            200,
            json=[
                {
                    "name": "La Estancia, Ixtlahuacán del Río",
                    "display_name": "La Estancia, Ixtlahuacán del Río",
                    "lat": "20.93",
                    "lon": "-103.19",
                },
                {
                    "name": "La Estancia, Zapopan",
                    "display_name": "La Estancia, Zapopan",
                    "lat": "20.67",
                    "lon": "-103.42",
                },
            ],
        )

    cliente = httpx.Client(transport=httpx.MockTransport(responder))
    resultados = nominatim.buscar("La Estancia", cliente)
    cliente.close()
    assert resultados[0]["nombre"] == "La Estancia, Zapopan"
    assert resultados[-1]["nombre"] == "La Estancia, Ixtlahuacán del Río"

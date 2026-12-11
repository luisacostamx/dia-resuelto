"""Pruebas de Places API (New) sin tráfico de red."""

from datetime import date

import httpx

from app.herramientas import google_places


def test_buscar_y_horario_de_dia_cerrado(tmp_path, monkeypatch):
    monkeypatch.setenv("GOOGLE_MAPS_API_KEY", "llave-de-prueba")
    monkeypatch.setattr(google_places, "_CACHE", tmp_path / "google.json")
    periods = [
        {
            "open": {"day": 0, "hour": 9, "minute": 0},
            "close": {"day": 0, "hour": 17, "minute": 0},
        }
    ]

    def responder(request):
        assert request.headers["X-Goog-Api-Key"] == "llave-de-prueba"
        assert "places.regularOpeningHours" in request.headers["X-Goog-FieldMask"]
        return httpx.Response(
            200,
            json={
                "places": [
                    {
                        "displayName": {"text": "Farmacia"},
                        "formattedAddress": "Av. X, Guadalajara",
                        "location": {"latitude": 20.67, "longitude": -103.34},
                        "regularOpeningHours": {"periods": periods},
                    }
                ]
            },
        )

    cliente = httpx.Client(transport=httpx.MockTransport(responder))
    resultado = google_places.buscar("farmacia", client=cliente)
    cliente.close()
    assert resultado[0]["nombre"] == "Farmacia"
    cerrado = google_places.horario_para(periods, date(2026, 12, 11))
    assert cerrado.abre == cerrado.cierra == "00:00"
    abierto = google_places.horario_para(periods, date(2026, 12, 13))
    assert abierto.abre == "09:00"
    assert abierto.cierra == "17:00"

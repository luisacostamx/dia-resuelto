"""Pruebas del mensaje de error visible en el estado del trabajo."""

from fastapi.testclient import TestClient

from app.main import app, trabajos


def test_trabajo_con_error_muestra_mensaje_legible():
    identificador = "prueba-error"
    trabajos[identificador] = {
        "estado": "error",
        "error": "El servicio de IA gratuito llegó a su límite; intenta más tarde",
        "eventos": [],
        "archivos": {},
    }
    respuesta = TestClient(app).get(f"/api/planes/{identificador}")
    assert respuesta.status_code == 200
    assert respuesta.json()["error"] == (
        "El servicio de IA está ocupado; intenta de nuevo más tarde."
    )
    assert "traza" not in respuesta.json()["error"].lower()
    trabajos.pop(identificador)

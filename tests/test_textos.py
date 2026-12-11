"""Pruebas de textos visibles sin ids internos ni jerga."""

from app.textos import humanizar


def test_humanizar_reemplaza_ids_y_limpia_jerga():
    tareas = [{"id": "t1", "descripcion": "recoger lentes"}]
    assert humanizar("Ruta OTP de t1", tareas) == "Ruta el sistema de rutas de recoger lentes"

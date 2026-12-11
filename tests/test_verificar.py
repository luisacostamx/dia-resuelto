from app.nodos.verificar import nodo
from app.plan import Lugar, Tarea


def test_verificar_marca_lugar_supuesto(monkeypatch):
    monkeypatch.setenv("MODO_DEMO", "0")
    lugar = Lugar(
        nombre="UNIAT",
        direccion="Centro de Guadalajara, Jalisco",
        lat=20.67,
        lon=-103.34,
        fuente="supuesto",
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
    salida = nodo({"tareas": [tarea], "itinerario": [], "intentos": 0})
    assert salida["verificacion"].ok is False
    assert salida["verificacion"].problemas[0].tipo == "lugar_no_encontrado"
    assert salida["notas"] == ["Me falta la dirección de UNIAT"]

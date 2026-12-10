from app.grafo.construir import construir_grafo
from app.plan import cargar_plan_demo


def test_grafo_completo_demo():
    p = cargar_plan_demo()
    updates = list(
        construir_grafo().stream(
            {
                "mensaje": p.mensaje_original,
                "tareas": p.tareas,
                "itinerario": p.itinerario,
                "intentos": 0,
            },
            stream_mode="updates",
        )
    )
    names = [n for u in updates for n in u]
    assert names.count("ubicar") == len(p.tareas) + 1  # + origen
    assert "armar" in names


def test_verificacion_fuerza_replanificar(monkeypatch):
    import app.nodos.verificar as verificar

    original = verificar.nodo

    def invalida(estado):
        r = original(estado)
        r["verificacion"] = r["verificacion"].model_copy(update={"ok": False})
        return r

    monkeypatch.setattr(verificar, "nodo", invalida)
    p = cargar_plan_demo()
    out = list(
        construir_grafo().stream(
            {
                "mensaje": p.mensaje_original,
                "tareas": p.tareas,
                "itinerario": p.itinerario,
                "intentos": 0,
            },
            stream_mode="updates",
        )
    )
    assert any("planificar" in u for u in out) and sum("verificar" in u for u in out) == 2

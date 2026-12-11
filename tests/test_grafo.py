from app.grafo.construir import construir_grafo
from app.plan import Plan, cargar_plan_demo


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
    assert "cercanos" in names
    assert "armar" in names
    plan_armado = next(u["armar"]["plan"] for u in updates if "armar" in u)
    assert isinstance(plan_armado, Plan)
    assert plan_armado.origen == p.origen
    assert plan_armado.itinerario == p.itinerario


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


def test_lugar_no_encontrado_no_replanifica():
    from app.grafo.construir import _siguiente
    from app.plan import Problema, Verificacion

    estado = {
        "verificacion": Verificacion(
            ok=False,
            problemas=[Problema(tipo="lugar_no_encontrado", detalle="No se encontró")],
        ),
        "intentos": 1,
    }
    assert _siguiente(estado) == "armar"

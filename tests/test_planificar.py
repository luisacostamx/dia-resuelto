from app.plan import Horario, Lugar, Tarea


def _tarea(id_, tipo="flexible", hora=None, abre="00:00", cierra="23:59"):
    return Tarea(
        id=id_,
        descripcion=f"Vuelta {id_}",
        tipo=tipo,
        hora_fija=hora,
        duracion_min=10,
        lugar=Lugar(
            nombre=id_,
            direccion="",
            lat=20.0,
            lon=-103.0,
            fuente="supuesto",
            horario=Horario(abre=abre, cierra=cierra),
        ),
        que_llevar=[],
    )


def _matriz(ids, costo=20):
    return {
        desde: {hasta: (0 if desde == hasta else costo) for hasta in ids}
        for desde in ["origen", *ids]
    }


def _sin_ia(monkeypatch, modulo):
    def falla(*args):
        raise RuntimeError("LLM no disponible")

    monkeypatch.setattr(modulo, "llamar_estructurado", falla)


def test_planifica_orden_optimo_y_plan_b_regla(monkeypatch):
    import app.nodos.planificar as planificar

    monkeypatch.setenv("MODO_DEMO", "0")
    tareas = [
        _tarea("t1", "fija", "2026-12-11T10:00:00-06:00"),
        _tarea("t2"),
        _tarea("t3"),
    ]
    matriz = _matriz([t.id for t in tareas])
    matriz["origen"].update({"t1": 40, "t2": 5, "t3": 20})
    matriz["t2"].update({"t1": 5, "t3": 5})
    matriz["t3"].update({"t1": 5, "t2": 5})
    _sin_ia(monkeypatch, planificar)
    out = planificar.nodo(
        {
            "fecha": "2026-12-11",
            "hora_salida": "08:00",
            "tareas": tareas,
            "matriz": matriz,
        }
    )
    assert out["orden"] == ["t2", "t3", "t1"]
    assert "t3" not in out["plan_b"][0].entonces
    assert out["notas"][0].startswith("Orden:")


def test_planifica_respeta_fija_y_espera_apertura(monkeypatch):
    import app.nodos.planificar as planificar

    monkeypatch.setenv("MODO_DEMO", "0")
    tareas = [
        _tarea("t1", "flexible", abre="09:00"),
        _tarea("t2", "fija", "2026-12-11T10:00:00-06:00"),
    ]
    matriz = _matriz([t.id for t in tareas], 10)
    _sin_ia(monkeypatch, planificar)
    out = planificar.nodo(
        {
            "fecha": "2026-12-11",
            "hora_salida": "08:00",
            "tareas": tareas,
            "matriz": matriz,
        }
    )
    assert out["orden"] == ["t1", "t2"]


def test_planifica_reintento_descarta_orden_anterior(monkeypatch):
    import app.nodos.planificar as planificar

    monkeypatch.setenv("MODO_DEMO", "0")
    _sin_ia(monkeypatch, planificar)
    tareas = [_tarea("t1"), _tarea("t2")]
    out = planificar.nodo(
        {
            "fecha": "2026-12-11",
            "hora_salida": "08:00",
            "tareas": tareas,
            "matriz": _matriz([t.id for t in tareas]),
            "intentos": 1,
            "orden": ["t1", "t2"],
            "verificacion": {"ok": False, "problemas": [{"tipo": "cerrado", "detalle": "x"}]},
        }
    )
    assert out["orden"] == ["t2", "t1"]


def test_planifica_respeta_despues_de(monkeypatch):
    import app.nodos.planificar as planificar
    from app.grafo.tipos import Pendiente

    monkeypatch.setenv("MODO_DEMO", "0")
    tareas = [_tarea("t1"), _tarea("t2")]
    pendientes = [
        Pendiente(
            id="t1",
            descripcion="Primero",
            tipo="flexible",
            hora_fija=None,
            duracion_min=10,
            nombre_lugar="uno",
            lugar_texto="uno",
            generico=False,
            hora_limite=None,
            categoria="otro",
            que_llevar=[],
            despues_de=None,
        ),
        Pendiente(
            id="t2",
            descripcion="Después",
            tipo="flexible",
            hora_fija=None,
            duracion_min=10,
            nombre_lugar="dos",
            lugar_texto="dos",
            generico=False,
            hora_limite=None,
            categoria="otro",
            que_llevar=[],
            despues_de="t1",
        ),
    ]
    _sin_ia(monkeypatch, planificar)
    salida = planificar.nodo(
        {
            "fecha": "2026-12-11",
            "hora_salida": "08:00",
            "tareas": tareas,
            "pendientes": pendientes,
            "matriz": _matriz(["t1", "t2"]),
        }
    )
    assert salida["orden"] == ["t1", "t2"]


def test_planifica_considera_hora_limite(monkeypatch):
    import app.nodos.planificar as planificar

    monkeypatch.setenv("MODO_DEMO", "0")
    _sin_ia(monkeypatch, planificar)
    tarea = _tarea("t1").model_copy(
        update={"hora_limite": "2026-12-11T08:15:00-06:00"}
    )
    salida = planificar.nodo(
        {
            "fecha": "2026-12-11",
            "hora_salida": "08:00",
            "tareas": [tarea],
            "matriz": {"origen": {"origen": 0, "t1": 20}, "t1": {"t1": 0}},
        }
    )
    assert any("Ningún orden cumple" in texto for texto in salida["supuestos"])


def test_desempate_cercano_prefiere_orden_mencionado(monkeypatch):
    import app.nodos.planificar as planificar

    monkeypatch.setenv("MODO_DEMO", "0")
    _sin_ia(monkeypatch, planificar)
    tareas = [_tarea("t1"), _tarea("t2")]
    matriz = {
        "origen": {"origen": 0, "t1": 10, "t2": 10},
        "t1": {"t1": 0, "t2": 10},
        "t2": {"t1": 12, "t2": 0},
    }
    salida = planificar.nodo(
        {
            "fecha": "2026-12-11",
            "hora_salida": "08:00",
            "tareas": tareas,
            "matriz": matriz,
        }
    )
    assert salida["orden"] == ["t1", "t2"]


def test_calcula_salida_mas_tarde_para_cita_fija(monkeypatch):
    import app.nodos.planificar as planificar

    monkeypatch.setenv("MODO_DEMO", "0")
    tarea = _tarea("t1", "fija", "2026-12-11T10:00:00-06:00")
    hora = planificar._hora_inicio(
        ["t1"],
        {"t1": tarea},
        {"origen": {"t1": 30}},
        None,
        "2026-12-11",
    )
    assert hora.isoformat() == "2026-12-11T09:20:00-06:00"

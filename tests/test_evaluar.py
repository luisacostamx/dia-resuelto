"""Pruebas de propiedades de evaluación sin invocar el grafo ni la red."""

from scripts.evaluar import revisar


def test_revisa_propiedades_con_plan_simulado():
    caso = {
        "n_pendientes": 2,
        "fijas": {"clínica": "10:00"},
        "orden_relativo": [["clínica", "lentes"]],
        "regresa": False,
        "con_limite": ["lentes"],
        "genericos": ["farmacia"],
        "no_encontrados_max": 0,
    }
    interpretacion = {
        "pendientes": [
            {
                "id": "t1",
                "descripcion": "Cita en clínica",
                "hora_fija": "10:00",
                "hora_limite": None,
                "lugar_texto": "Clínica",
                "generico": False,
            },
            {
                "id": "t2",
                "descripcion": "Recoger lentes en farmacia",
                "hora_fija": None,
                "hora_limite": "14:00",
                "lugar_texto": "farmacia",
                "generico": True,
            },
        ],
        "regresa_a_origen": False,
        "supuestos": [],
    }
    plan = {
        "tareas": [
            {"id": "t1", "descripcion": "Cita en clínica"},
            {"id": "t2", "descripcion": "Recoger lentes"},
        ],
        "orden": ["t1", "t2"],
        "verificacion": {"problemas": []},
        "avisos": [],
        "supuestos": [],
        "notas": [],
        "plan_b": [],
    }
    assert revisar(caso, interpretacion, plan) == []


def test_falla_si_textos_visibles_exponen_ids():
    caso = {
        "n_pendientes": 0,
        "fijas": {},
        "orden_relativo": [],
        "regresa": False,
        "con_limite": [],
        "genericos": [],
        "no_encontrados_max": 0,
    }
    interpretacion = {
        "pendientes": [],
        "regresa_a_origen": False,
        "supuestos": [],
    }
    plan = {
        "tareas": [],
        "orden": [],
        "verificacion": {"problemas": []},
        "avisos": ["Haz t2 luego"],
        "supuestos": [],
        "notas": [],
        "plan_b": [],
    }
    assert "un texto para la persona contiene un id interno" in revisar(
        caso, interpretacion, plan
    )

from app.nodos.armar import nodo
from app.plan import cargar_plan_demo


def test_armar_calcula_resumen_del_itinerario():
    demo = cargar_plan_demo()
    out = nodo(
        {
            "mensaje": "vueltas",
            "fecha": demo.fecha,
            "lugares": {"origen": demo.origen},
            "regresa_a_origen": True,
            "tareas": demo.tareas,
            "itinerario": demo.itinerario,
            "clima": [],
            "avisos": [],
            "verificacion": demo.verificacion,
            "plan_b": [],
            "supuestos": ["uno", "uno", "dos"],
        }
    )
    plan = out["plan"]
    assert plan.resumen.sale_de_casa == demo.itinerario[0].sale
    assert plan.resumen.termina == demo.itinerario[-1].salida
    assert plan.resumen.minutos_transporte == 28
    assert plan.resumen.minutos_caminando == 7
    assert plan.resumen.costo_total_mxn == 11.0
    assert plan.resumen.transbordos == 1
    assert plan.regreso == demo.origen
    assert plan.supuestos == ["uno", "dos"]

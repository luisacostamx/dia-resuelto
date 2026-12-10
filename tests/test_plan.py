from app.plan import Plan, cargar_plan_demo


def test_demo_es_plan_valido():
    assert isinstance(cargar_plan_demo(), Plan)

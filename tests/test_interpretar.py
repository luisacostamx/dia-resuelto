from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import pytest

from app.grafo.tipos import Interpretacion, Pendiente
from app.nodos import interpretar


def _pendiente(id_, tipo="flexible", hora=None):
    return Pendiente(
        id=id_,
        descripcion=f"Vuelta {id_}",
        tipo=tipo,
        hora_fija=hora,
        duracion_min=30,
        nombre_lugar="el lugar que dijo",
        lugar_texto="el lugar que dijo",
        generico=False,
        hora_limite=None,
        categoria="otro",
        que_llevar=[],
        despues_de=None,
    )


def _interpretacion(pendientes):
    return Interpretacion(
        fecha="2026-12-11",
        hora_salida="08:00",
        origen_texto="mi casa",
        regresa_a_origen=True,
        pendientes=pendientes,
        supuestos=[],
    )


def test_interpretar_limita_a_seis_y_normaliza_ids(monkeypatch):
    import app.nodos.interpretar as interpretar

    monkeypatch.setenv("MODO_DEMO", "0")
    pendientes = [_pendiente("duplicado") for _ in range(7)]
    monkeypatch.setattr(
        interpretar,
        "llamar_estructurado",
        lambda *args: _interpretacion(pendientes),
    )
    out = interpretar.nodo({"mensaje": "muchas vueltas"})
    assert [p.id for p in out["pendientes"]] == [f"t{i}" for i in range(1, 7)]
    assert len(out["supuestos"]) == 1  # solo el aviso de límite; renumerar es interno


def test_interpretar_rechaza_hora_fija_invalida(monkeypatch):
    import app.nodos.interpretar as interpretar

    monkeypatch.setenv("MODO_DEMO", "0")
    resultado = _interpretacion([_pendiente("t1", "fija", "25:71")])
    monkeypatch.setattr(interpretar, "llamar_estructurado", lambda *args: resultado)
    with pytest.raises(ValueError, match="inválida"):
        interpretar.nodo({"mensaje": "cita"})


def test_interpretar_corrige_ids_repetidos(monkeypatch):
    import app.nodos.interpretar as interpretar

    monkeypatch.setenv("MODO_DEMO", "0")
    resultado = _interpretacion([_pendiente("t1"), _pendiente("t1")])
    monkeypatch.setattr(interpretar, "llamar_estructurado", lambda *args: resultado)
    out = interpretar.nodo({"mensaje": "dos vueltas"})
    assert [p.id for p in out["pendientes"]] == ["t1", "t2"]


def test_interpretar_incluye_fechas_locales_en_prompt(monkeypatch):
    import app.nodos.interpretar as interpretar

    monkeypatch.setenv("MODO_DEMO", "0")
    hoy = datetime.now(ZoneInfo("America/Mexico_City")).date()
    capturado = {}

    def fake(system, usuario, modelo):
        capturado["usuario"] = usuario
        return _interpretacion([_pendiente("t1")])

    monkeypatch.setattr(interpretar, "llamar_estructurado", fake)
    interpretar.nodo({"mensaje": "mañana"})
    assert hoy.isoformat() in capturado["usuario"]
    assert (hoy + timedelta(days=1)).isoformat() in capturado["usuario"]


def test_interpretar_dependencia_y_duracion_de_evento(monkeypatch):
    import app.nodos.interpretar as interpretar

    monkeypatch.setenv("MODO_DEMO", "0")
    evento = _pendiente("t1", "fija", "13:00").model_copy(
        update={"categoria": "evento", "duracion_min": 300}
    )
    posterior = _pendiente("t2").model_copy(update={"despues_de": "t1"})
    resultado = _interpretacion([evento, posterior]).model_copy(
        update={"supuestos": ["Estimé 300 min; indica a qué hora sales."]}
    )
    capturado = {}

    def fake(system, usuario, modelo):
        capturado["system"] = system
        return resultado

    monkeypatch.setattr(interpretar, "llamar_estructurado", fake)
    salida = interpretar.nodo({"mensaje": "Después del evento voy a casa"})
    assert salida["pendientes"][1].despues_de == "t1"
    assert salida["pendientes"][0].duracion_min == 300
    assert "hackatón/jornada 300" in capturado["system"]


def test_repara_dependencia_omitida_y_deja_salida_no_dicha(monkeypatch):
    import app.nodos.interpretar as interpretar

    monkeypatch.setenv("MODO_DEMO", "0")
    primero = _pendiente("otro-id", "fija", "10:00")
    segundo = _pendiente("otro-id").model_copy(update={"descripcion": "Luego recoger lentes"})
    resultado = _interpretacion([primero, segundo]).model_copy(update={"hora_salida": None})
    monkeypatch.setattr(interpretar, "llamar_estructurado", lambda *args: resultado)
    salida = interpretar.nodo({"mensaje": "A las 10 clínica, luego recoger lentes"})
    assert salida["hora_salida"] is None
    assert salida["pendientes"][1].despues_de == "t1"
    assert "t1" not in salida["notas"][0]


def test_no_acepta_salida_inventada_y_extrae_la_dicha(monkeypatch):
    import app.nodos.interpretar as interpretar

    monkeypatch.setenv("MODO_DEMO", "0")
    resultado = _interpretacion([_pendiente("t1")])
    monkeypatch.setattr(interpretar, "llamar_estructurado", lambda *args: resultado)
    sin_hora = interpretar.nodo({"mensaje": "Mañana tengo que ir a la clínica"})
    con_hora = interpretar.nodo({"mensaje": "Mañana salgo de Ciudad del Sol en Zapopan a las 8:30"})
    assert sin_hora["hora_salida"] is None
    assert con_hora["hora_salida"] == "08:30"


def test_calcula_duracion_hasta_salida_explicita(monkeypatch):
    import app.nodos.interpretar as interpretar

    monkeypatch.setenv("MODO_DEMO", "0")
    evento = _pendiente("t1", "fija", "13:00").model_copy(
        update={
            "descripcion": "Ir al hackatón",
            "nombre_lugar": "UNIAT",
            "categoria": "evento",
            "duracion_min": 30,
        }
    )
    resultado = _interpretacion([evento])
    monkeypatch.setattr(interpretar, "llamar_estructurado", lambda *args: resultado)
    salida = interpretar.nodo({"mensaje": "Llego al hackatón a la 1 y salgo del hackatón a las 6"})
    assert salida["pendientes"][0].duracion_min == 300


def test_mensaje_sin_vueltas_avisa(monkeypatch):
    import pytest

    import app.nodos.interpretar as interpretar

    monkeypatch.setenv("MODO_DEMO", "0")
    monkeypatch.setattr(interpretar, "llamar_estructurado", lambda *a: _interpretacion([]))
    with pytest.raises(interpretar.SinVueltas):
        interpretar.nodo({"mensaje": "hola"})


def test_farmacia_y_cajero_son_vueltas_rapidas(monkeypatch):
    import app.nodos.interpretar as interpretar

    farmacia = _pendiente("t1").model_copy(
        update={
            "descripcion": "Surtir la receta",
            "nombre_lugar": "una farmacia",
            "lugar_texto": "una farmacia",
            "categoria": "salud",
            "generico": True,
        }
    )
    cita = _pendiente("t2", tipo="fija", hora="10:00").model_copy(
        update={
            "descripcion": "Cita médica",
            "nombre_lugar": "Hospital Civil",
            "categoria": "salud",
        }
    )
    salida, _ = interpretar._duraciones_base(
        [farmacia, cita], "pasar a una farmacia y cita a las 10"
    )
    assert salida[0].duracion_min == 15
    assert salida[1].duracion_min == 60


def test_un_oxxo_es_generico():
    """«un Oxxo» se busca cerca de la ruta; «el Oxxo de Av. México» no se toca."""
    oxxo = _pendiente("t1").model_copy(
        update={"descripcion": "Pasar a un Oxxo", "nombre_lugar": "Oxxo", "lugar_texto": "Oxxo"}
    )
    farmacia = _pendiente("t2").model_copy(
        update={"nombre_lugar": "Farmacia Guadalajara", "lugar_texto": "Farmacia Guadalajara"}
    )
    hechos = interpretar._genericos([oxxo, farmacia], "También pasar a un Oxxo.")
    assert hechos[0].generico is True
    assert hechos[1].generico is False
    fijo = oxxo.model_copy(update={"descripcion": "Pasar al Oxxo"})
    assert interpretar._genericos([fijo], "pasar al Oxxo de Av. México")[0].generico is False


@pytest.mark.parametrize(
    ("mensaje", "esperada"),
    [
        ("El lunes salgo a las 8 de la mañana", "2026-12-14"),   # sábado → lunes 14
        ("el martes voy al banco", "2026-12-15"),
        ("el sábado voy al tianguis", "2026-12-19"),            # hoy es sábado: el próximo
        ("hoy sábado voy al tianguis", "2026-12-12"),
        ("mañana voy al banco a las 10 de la mañana", "2026-12-13"),
        ("pasado mañana voy al banco", "2026-12-14"),
        ("salgo a las 8 de la mañana al banco", None),            # «de la mañana» es hora
        ("el lunes o el martes, cuando se pueda", None),
    ],
)
def test_fecha_del_mensaje(mensaje, esperada):
    from datetime import date

    hoy = date(2026, 12, 12)  # sábado
    resultado = interpretar.fecha_del_mensaje(mensaje, hoy)
    assert (resultado.isoformat() if resultado else None) == esperada


def test_el_lunes_corrige_fecha_de_la_ia(monkeypatch):
    """La IA dijo martes; el mensaje dice «el lunes»: gana el código."""
    import app.nodos.interpretar as m

    monkeypatch.setenv("MODO_DEMO", "0")
    hoy = datetime.now(ZoneInfo("America/Mexico_City")).date()
    lunes = hoy + timedelta(days=(0 - hoy.weekday()) % 7 or 7)
    capturado = {}

    def fake(system, usuario, modelo):
        capturado["usuario"] = usuario
        mal = _interpretacion([_pendiente("t1")])
        return mal.model_copy(update={"fecha": (lunes + timedelta(days=1)).isoformat()})

    monkeypatch.setattr(m, "llamar_estructurado", fake)
    salida = m.nodo({"mensaje": "El lunes voy al banco"})
    assert salida["fecha"] == lunes.isoformat()
    assert f"lunes {lunes.isoformat()}" in capturado["usuario"]

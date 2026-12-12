"""Pruebas de la integración DENUE sin tráfico de red."""

import httpx

from app.herramientas import denue


def test_texto_sin_resultados_devuelve_lista_vacia(tmp_path, monkeypatch):
    monkeypatch.setenv("DENUE_TOKEN", "token-secreto")
    monkeypatch.setattr(denue, "_CACHE", tmp_path / "denue.json")
    cliente = httpx.Client(
        transport=httpx.MockTransport(
            lambda request: httpx.Response(200, text="No hay resultados.")
        )
    )

    assert denue.buscar("farmacia", (20.68, -103.34), 500, cliente) == []
    cliente.close()


def test_error_http_no_expone_token_en_log(tmp_path, monkeypatch, caplog):
    token = "token-muy-secreto"
    monkeypatch.setenv("DENUE_TOKEN", token)
    monkeypatch.setattr(denue, "_CACHE", tmp_path / "denue.json")
    monkeypatch.setattr(denue, "_AVISADO", False)
    cliente = httpx.Client(transport=httpx.MockTransport(lambda request: httpx.Response(403)))

    assert denue.buscar("farmacia", (20.68, -103.34), 500, cliente) == []
    cliente.close()
    assert token not in caplog.text
    assert "DENUE no disponible" in caplog.text


def test_clinica_46_descarta_notaria_y_encuentra_hospital(monkeypatch):
    from app.nodos import ubicar

    monkeypatch.setenv("MODO_DEMO", "0")
    monkeypatch.setenv("DENUE_TOKEN", "token-de-prueba")
    monkeypatch.delenv("GOOGLE_MAPS_API_KEY", raising=False)
    monkeypatch.setattr(ubicar, "buscar", lambda texto, **kwargs: [])
    resultados = [
        {
            "nombre": "NOTARIA PUBLICA NO 46",
            "direccion": "Centro, Guadalajara",
            "lat": 20.67,
            "lon": -103.34,
            "categoria": "Servicios de notaría",
        },
        {
            "nombre": "HOSPITAL GENERAL REGIONAL NO 46",
            "direccion": "Lázaro Cárdenas 2063, col. 8 de Julio",
            "lat": 20.64701519,
            "lon": -103.36023258,
            "categoria": "Hospitales generales del sector público",
        },
    ]
    monkeypatch.setattr(ubicar.denue, "buscar", lambda *args: resultados)

    salida = ubicar.nodo(
        {
            "id": "t1",
            "texto": "clínica 46 del IMSS",
            "nombre": "clínica 46 del IMSS",
            "categoria": "salud",
        }
    )

    lugar = salida["lugares"]["t1"]
    assert lugar.nombre == "clínica 46 del IMSS"
    assert lugar.direccion == "Lázaro Cárdenas 2063, col. 8 de Julio"
    assert lugar.fuente == "denue"
    assert any("directorio del INEGI" in texto for texto in salida["supuestos"])


def test_farmacia_cercana_usa_denue_tras_google_vacio(monkeypatch):
    from app.grafo.tipos import Pendiente
    from app.nodos import cercanos
    from app.plan import Lugar

    monkeypatch.setenv("MODO_DEMO", "0")
    monkeypatch.setenv("GOOGLE_MAPS_API_KEY", "llave-de-prueba")
    monkeypatch.setenv("DENUE_TOKEN", "token-de-prueba")
    monkeypatch.setattr(cercanos.google_places, "buscar", lambda *args, **kwargs: [])
    llamadas = []

    def buscar(palabra, centro, metros):
        llamadas.append((palabra, centro, metros))
        return [
            {
                "nombre": "Farmacia cercana",
                "direccion": "Av. Vallarta 100, Americana",
                "lat": 20.68,
                "lon": -103.34,
            }
        ]

    monkeypatch.setattr(cercanos.denue, "buscar", buscar)
    pendiente = Pendiente(
        id="t1",
        descripcion="Comprar medicina",
        tipo="flexible",
        hora_fija=None,
        duracion_min=20,
        nombre_lugar="una farmacia",
        lugar_texto="una farmacia",
        generico=True,
        categoria="salud",
        que_llevar=[],
        despues_de=None,
        hora_limite=None,
    )
    ancla = Lugar(
        nombre="Casa",
        direccion="",
        lat=20.68,
        lon=-103.34,
        fuente="nominatim",
        horario=None,
    )

    salida = cercanos.nodo({"pendientes": [pendiente], "lugares": {"origen": ancla}})

    assert llamadas == [("farmacia", (20.68, -103.34), 800)]
    assert salida["lugares"]["t1"].fuente == "denue"


def test_formato_nombre_de_denue():
    from app.herramientas.denue import formato_nombre

    assert formato_nombre("FARMACIA CARREY") == "Farmacia Carrey"
    assert formato_nombre("HOSPITAL GENERAL REGIONAL NO 46") == "Hospital General Regional No. 46"
    assert formato_nombre("TIENDA IMSS DEL CAMPESINO") == "Tienda IMSS del Campesino"
    assert formato_nombre("LAZARO CARDENAS 2063, 8 DE JULIO") == "Lazaro Cardenas 2063, 8 de Julio"
    assert formato_nombre("Plaza del Sol") == "Plaza del Sol"


def test_nombre_sin_clave_de_sucursal():
    assert denue.formato_nombre("OXXO SUC 50CR6 ANDADOR ZARAGOZA GDL") == "OXXO Andador Zaragoza"
    assert denue.formato_nombre("OXXO GAS SUC OBLATOS E09531") == "OXXO Gas Oblatos"
    assert denue.formato_nombre("7 ELEVEN SUC 0291 PABLO NERUDA") == "7-Eleven Pablo Neruda"
    assert (
        denue.formato_nombre("BANCO DEL BAJIO SUCURSAL CHAPALITA")
        == "Banco del Bajio Sucursal Chapalita"
    )
    assert denue.formato_nombre("UMF NO 46") == "UMF No. 46"


def test_sin_numero_de_tienda():
    from app.herramientas.denue import sin_numero_de_tienda

    assert sin_numero_de_tienda("Office Max 197") == "Office Max"
    assert sin_numero_de_tienda("Farmacias Guadalajara #1203") == "Farmacias Guadalajara"
    hgr = "Hospital General Regional No. 46"
    assert sin_numero_de_tienda(hgr) == hgr
    assert sin_numero_de_tienda("Farmacia Carrey") == "Farmacia Carrey"
    assert sin_numero_de_tienda("Escuela Preparatoria 5") == "Escuela Preparatoria 5"
    assert (
        sin_numero_de_tienda("Unidad de Medicina Familiar 46") == "Unidad de Medicina Familiar 46"
    )

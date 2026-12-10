import httpx

from app.nodos import ubicar


def _respuesta(_request):
    return httpx.Response(
        200,
        json=[
            {
                "name": "Hospital Civil",
                "display_name": "Hospital Civil, Centro, Guadalajara, Jalisco",
                "lat": "20.67",
                "lon": "-103.34",
                "category": "healthcare",
                "type": "hospital",
            }
        ],
    )


def test_ubicar_resultado(tmp_path, monkeypatch):
    from app.herramientas import nominatim

    monkeypatch.setenv("MODO_DEMO", "0")
    monkeypatch.setattr(nominatim, "_CACHE", tmp_path / "cache.json")
    monkeypatch.setattr(nominatim, "_ULTIMA_PETICION", 0.0)
    cliente = httpx.Client(transport=httpx.MockTransport(_respuesta))
    monkeypatch.setattr(ubicar, "buscar", lambda texto: nominatim.buscar(texto, cliente))
    salida = ubicar.nodo({"id": "t1", "texto": "el Hospital Civil", "categoria": "salud"})
    cliente.close()
    lugar = salida["lugares"]["t1"]
    assert lugar.fuente == "nominatim"
    assert lugar.horario.abre == "07:00"
    assert "Tomé «el Hospital Civil»" in salida["supuestos"][0]


def test_ubicar_sin_resultado_usa_centro(monkeypatch):
    monkeypatch.setenv("MODO_DEMO", "0")
    monkeypatch.setattr(ubicar, "buscar", lambda texto: [])
    salida = ubicar.nodo({"id": "t1", "texto": "mi sitio", "categoria": "otro"})
    lugar = salida["lugares"]["t1"]
    assert lugar.fuente == "supuesto"
    assert "No encontré «mi sitio»" in salida["supuestos"][0]
    assert lugar.nombre == "mi sitio"


def test_ubicar_prueba_direccion_de_parentesis_sin_numero(monkeypatch):
    monkeypatch.setenv("MODO_DEMO", "0")
    consultas = []

    def buscar(texto):
        consultas.append(texto)
        if texto == "Chimalhuacán, Ciudad del Sol, Zapopan":
            return [
                {
                    "nombre": "UNIAT",
                    "direccion": texto,
                    "lat": 20.65,
                    "lon": -103.4,
                }
            ]
        return []

    monkeypatch.setattr(ubicar, "buscar", buscar)
    salida = ubicar.nodo(
        {
            "id": "t1",
            "texto": "UNIAT (Chimalhuacán 20, Ciudad del Sol, Zapopan)",
            "categoria": "evento",
        }
    )
    assert salida["lugares"]["t1"].fuente == "nominatim"
    assert consultas[3] == "Chimalhuacán, Ciudad del Sol, Zapopan"


def test_nominatim_cache_y_limite(tmp_path, monkeypatch):
    from app.herramientas import nominatim

    monkeypatch.setenv("MODO_DEMO", "0")
    monkeypatch.setattr(nominatim, "_CACHE", tmp_path / "nominatim.json")
    reloj = iter([10.0, 10.0, 10.0, 11.0, 11.0])
    esperas = []
    monkeypatch.setattr(nominatim.time, "monotonic", lambda: next(reloj))
    monkeypatch.setattr(nominatim.time, "sleep", esperas.append)
    monkeypatch.setattr(nominatim, "_ULTIMA_PETICION", 0.0)
    llamadas = []

    def responder(request):
        llamadas.append(request)
        return _respuesta(request)

    cliente = httpx.Client(transport=httpx.MockTransport(responder))
    primero = nominatim.buscar("Hospital Civil", cliente)
    segundo = nominatim.buscar("Clínica", cliente)
    cacheado = nominatim.buscar("  HOSPITAL   CIVIL ", cliente)
    cliente.close()
    assert cacheado == primero
    assert len(primero) == len(segundo) == 1
    assert len(llamadas) == 2
    assert esperas == [1.0]


def test_nominatim_mock_transport(tmp_path, monkeypatch):
    from app.herramientas import nominatim

    monkeypatch.setattr(nominatim, "_CACHE", tmp_path / "cache.json")
    monkeypatch.setattr(nominatim.time, "monotonic", lambda: 100.0)
    cliente = httpx.Client(transport=httpx.MockTransport(_respuesta))
    resultado = nominatim.buscar("Hospital", cliente)
    cliente.close()
    assert resultado[0]["lat"] == 20.67

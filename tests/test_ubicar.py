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
    monkeypatch.delenv("GOOGLE_MAPS_API_KEY", raising=False)
    monkeypatch.setattr(nominatim, "_CACHE", tmp_path / "cache.json")
    monkeypatch.setattr(nominatim, "_ULTIMA_PETICION", 0.0)
    cliente = httpx.Client(transport=httpx.MockTransport(_respuesta))
    monkeypatch.setattr(ubicar, "buscar", lambda texto: nominatim.buscar(texto, cliente))
    salida = ubicar.nodo({"id": "t1", "texto": "el Hospital Civil", "categoria": "salud"})
    cliente.close()
    lugar = salida["lugares"]["t1"]
    assert lugar.fuente == "nominatim"
    assert lugar.horario.abre == "07:00"
    assert "Encontré el Hospital Civil en" in salida["supuestos"][0]


def test_ubicar_sin_resultado_usa_centro(monkeypatch):
    monkeypatch.setenv("MODO_DEMO", "0")
    monkeypatch.delenv("GOOGLE_MAPS_API_KEY", raising=False)
    monkeypatch.setattr(ubicar, "buscar", lambda texto: [])
    salida = ubicar.nodo({"id": "t1", "texto": "mi sitio", "categoria": "otro"})
    lugar = salida["lugares"]["t1"]
    assert lugar.fuente == "supuesto"
    assert "No encontré «mi sitio»" in salida["supuestos"][0]
    assert lugar.nombre == "mi sitio"


def test_ubicar_generico_no_consulta(monkeypatch):
    monkeypatch.setenv("MODO_DEMO", "0")
    monkeypatch.setattr(ubicar, "buscar", lambda texto: (_ for _ in ()).throw(AssertionError()))
    salida = ubicar.nodo(
        {
            "id": "t1",
            "texto": "una farmacia",
            "nombre": "una farmacia",
            "categoria": "salud",
            "generico": True,
        }
    )
    assert salida["lugares"] == {}
    assert salida["notas"] == ["Buscaré «una farmacia» cerca de tu ruta"]


def test_ubicar_google_conserva_nombre_y_horario_real(monkeypatch):
    monkeypatch.setenv("MODO_DEMO", "0")
    monkeypatch.setenv("GOOGLE_MAPS_API_KEY", "llave-falsa")
    monkeypatch.setattr(
        ubicar.google_places,
        "buscar",
        lambda texto: [
            {
                "nombre": "Nombre de Google",
                "direccion": "C. Volcán Jorullo, El Colli",
                "lat": 20.65,
                "lon": -103.4,
                "horarios": [
                    {
                        "open": {"day": 0, "hour": 9, "minute": 0},
                        "close": {"day": 0, "hour": 17, "minute": 0},
                    }
                ],
            }
        ],
    )
    monkeypatch.setattr(
        ubicar,
        "buscar",
        lambda texto: (_ for _ in ()).throw(AssertionError("No debe usar Nominatim")),
    )
    salida = ubicar.nodo(
        {
            "id": "t1",
            "texto": "CEDI Patria",
            "nombre": "CEDI Patria",
            "categoria": "tienda",
            "fecha": "2026-12-13",
        }
    )
    lugar = salida["lugares"]["t1"]
    assert lugar.nombre == "CEDI Patria"
    assert lugar.fuente == "google"
    assert lugar.horario.abre == "09:00"
    assert not any("estimado" in s for s in salida["supuestos"])


def test_ubicar_google_sin_resultado_recurre_a_nominatim(monkeypatch):
    monkeypatch.setenv("MODO_DEMO", "0")
    monkeypatch.setenv("GOOGLE_MAPS_API_KEY", "llave-falsa")
    monkeypatch.setattr(ubicar.google_places, "buscar", lambda texto: [])
    monkeypatch.setattr(
        ubicar,
        "buscar",
        lambda texto: [{"nombre": "Sitio", "direccion": "Av. X", "lat": 20.6, "lon": -103.4}],
    )
    salida = ubicar.nodo(
        {
            "id": "t1",
            "texto": "Mi lugar",
            "nombre": "Mi lugar",
            "categoria": "otro",
        }
    )
    assert salida["lugares"]["t1"].fuente == "nominatim"


def test_ubicar_prueba_direccion_de_parentesis_sin_numero(monkeypatch):
    monkeypatch.setenv("MODO_DEMO", "0")
    monkeypatch.delenv("GOOGLE_MAPS_API_KEY", raising=False)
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


def test_ubicar_persona_en_zona_usa_ubicacion_aproximada(monkeypatch):
    monkeypatch.setenv("MODO_DEMO", "0")
    monkeypatch.delenv("GOOGLE_MAPS_API_KEY", raising=False)
    consultas = []

    def buscar(texto):
        consultas.append(texto)
        if texto == "Chapalita":
            return [
                {
                    "nombre": "Chapalita",
                    "direccion": "Chapalita, Guadalajara, Jalisco",
                    "lat": 20.66,
                    "lon": -103.4,
                }
            ]
        return []

    monkeypatch.setattr(ubicar, "buscar", buscar)
    salida = ubicar.nodo(
        {
            "id": "t1",
            "texto": "casa de mi hermana en Chapalita",
            "nombre": "casa de mi hermana",
            "categoria": "casa",
        }
    )
    lugar = salida["lugares"]["t1"]
    assert consultas[-1] == "Chapalita"
    assert lugar.nombre == "casa de mi hermana"
    assert lugar.fuente == "nominatim"
    assert lugar.lat == 20.66
    assert salida["supuestos"][0] == (
        "Ubicación aproximada: usé la colonia «Chapalita»; dime la dirección exacta"
    )


def test_lugar_de_zona_busca_sucursal_cerca(monkeypatch):
    monkeypatch.setenv("MODO_DEMO", "0")
    monkeypatch.delenv("GOOGLE_MAPS_API_KEY", raising=False)
    consultas = []

    def buscar(texto, **kwargs):
        consultas.append((texto, kwargs))
        if texto == "Vallarta":
            return [
                {
                    "nombre": "Vallarta",
                    "direccion": "Vallarta",
                    "lat": 20.67,
                    "lon": -103.39,
                }
            ]
        if texto == "Salud Digna":
            return [
                {
                    "nombre": "Salud Digna",
                    "direccion": "Sucursal Vallarta",
                    "lat": 20.671,
                    "lon": -103.391,
                }
            ]
        return []

    monkeypatch.setattr(ubicar, "buscar", buscar)
    salida = ubicar.nodo(
        {"id": "t1", "texto": "Salud Digna de Vallarta", "nombre": "Salud Digna Vallarta"}
    )
    assert salida["lugares"]["t1"].nombre == "Salud Digna Vallarta"
    assert consultas[-1][0] == "Salud Digna"
    assert consultas[-1][1]["bounded"] is True


def test_cajero_sin_resultado_usa_plaza_aproximada(monkeypatch):
    monkeypatch.setenv("MODO_DEMO", "0")
    monkeypatch.delenv("GOOGLE_MAPS_API_KEY", raising=False)
    consultas = []

    def buscar(texto, **kwargs):
        consultas.append(texto)
        if texto == "Plaza Patria":
            return [
                {
                    "nombre": "Plaza Patria",
                    "direccion": "Zapopan",
                    "lat": 20.72,
                    "lon": -103.39,
                }
            ]
        return []

    monkeypatch.setattr(ubicar, "buscar", buscar)
    salida = ubicar.nodo({"id": "t1", "texto": "cajero de Plaza Patria", "nombre": "cajero"})
    assert salida["lugares"]["t1"].nombre == "cajero"
    assert salida["lugares"]["t1"].lat == 20.72
    assert "Ubicación aproximada" in salida["supuestos"][0]


def test_extrae_prefijo_de_colonia(monkeypatch):
    monkeypatch.setenv("MODO_DEMO", "0")
    monkeypatch.delenv("GOOGLE_MAPS_API_KEY", raising=False)
    consultas = []

    def buscar(texto):
        consultas.append(texto)
        if texto == "La Estancia":
            return [{"nombre": texto, "direccion": texto, "lat": 20.7, "lon": -103.4}]
        return []

    monkeypatch.setattr(ubicar, "buscar", buscar)
    ubicar.nodo({"id": "t1", "texto": "mi casa en la colonia La Estancia", "nombre": "mi casa"})
    assert "La Estancia" in consultas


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


def test_google_sin_permiso_usa_openstreetmap(monkeypatch):
    """Si Google responde 403, el plan sigue con Nominatim en vez de fallar."""
    import httpx

    from app.herramientas import google_places

    monkeypatch.setenv("GOOGLE_MAPS_API_KEY", "prueba")
    monkeypatch.setenv("MODO_DEMO", "0")
    monkeypatch.setattr(google_places, "_leer_cache", lambda: {}, raising=False)
    cliente = httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(403, json={})))
    assert google_places.buscar("Plaza del Sol", client=cliente) == []

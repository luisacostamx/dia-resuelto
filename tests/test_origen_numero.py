"""Lugares con número («clínica 46») y origen «mi casa»."""

from app.grafo.construir import _repartir
from app.nodos import ubicar
from app.textos import coincide_numero, es_casa, numeros_de_lugar


def test_es_casa():
    for texto in ("", "casa", "Mi casa", "tu casa.", "mi domicilio", "mi depa"):
        assert es_casa(texto)
    for texto in ("Parque González Gallo", "casa de mi tía en Atemajac", "Av. México 2300"):
        assert not es_casa(texto)


def test_numeros_de_lugar_solo_los_que_nombran_al_lugar():
    assert numeros_de_lugar("clínica 46 del IMSS") == {"46"}
    assert numeros_de_lugar("UMF No. 12") == {"12"}
    assert numeros_de_lugar("Escuela Primaria 105 en Zapopan") == {"105"}
    assert numeros_de_lugar("Chimalhuacán 20, Ciudad del Sol") == set()
    assert numeros_de_lugar("C. Volcán Jorullo 4654, 45070 Zapopan") == set()


def test_coincide_numero():
    assert not coincide_numero("clínica 46 del IMSS", "Clinica 34 del IMSS, Av. López de Legazpi")
    assert coincide_numero("clínica 46 del IMSS", "UMF 46 IMSS, Av. Patria")
    assert coincide_numero("Plaza del Sol", "Plaza del Sol, 2375, López Mateos")


def _envio(texto, ident="t1"):
    return {
        "id": ident,
        "texto": texto,
        "nombre": texto,
        "categoria": "salud",
        "generico": False,
        "fecha": "2026-12-11",
    }


def test_ubicar_descarta_otro_numero(monkeypatch):
    monkeypatch.delenv("GOOGLE_MAPS_API_KEY", raising=False)
    monkeypatch.setenv("MODO_DEMO", "0")
    monkeypatch.setattr(
        ubicar,
        "buscar",
        lambda consulta, **_: [
            {
                "nombre": "Clinica 34 del IMSS",
                "direccion": "Av. Legazpi",
                "lat": 20.6,
                "lon": -103.3,
            }
        ],
    )
    salida = ubicar.nodo(_envio("clínica 46 del IMSS"))
    assert salida["lugares"]["t1"].fuente == "supuesto"
    assert "necesito su dirección" in salida["supuestos"][0]


def test_origen_casa_no_se_busca(monkeypatch):
    monkeypatch.setenv("MODO_DEMO", "0")

    def no_buscar(*_a, **_k):
        raise AssertionError("no debe buscar «casa» en el mapa")

    monkeypatch.setattr(ubicar, "buscar", no_buscar)
    salida = ubicar.nodo(_envio("mi casa", ident="origen"))
    assert salida["lugares"]["origen"].fuente == "supuesto"
    assert "No sé de dónde sales" in salida["supuestos"][0]


def test_repartir_usa_origen_guardado():
    envios = _repartir(
        {
            "origen_texto": "mi casa",
            "origen_guardado": "Av. Patria 1000, Zapopan",
            "pendientes": [],
            "fecha": "2026-12-11",
        }
    )
    origen = next(e for e in envios if e.node == "ubicar" and e.arg["id"] == "origen")
    assert origen.arg["texto"] == "Av. Patria 1000, Zapopan"
    assert origen.arg["nombre"] == "mi casa"

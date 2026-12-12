"""Genera el mapa del recorrido de la portada (app/static/portada/viaje.json).

Toma el plan de la demo (app/static/demo/plan.json) y las calles principales,
el Tren Ligero y los parques de OpenStreetMap, y los proyecta a un plano de
1000 unidades de ancho para que la portada los anime con el scroll.

Uso:
    uv run python -m app.salida.portada            # usa la copia de OSM en /tmp/osm/osm.json
    uv run python -m app.salida.portada --bajar    # la baja de Overpass primero

Datos de mapa © colaboradores de OpenStreetMap (ODbL).
"""

import json
import math
import sys
import urllib.parse
import urllib.request
from datetime import datetime
from pathlib import Path

from app.salida.pdf import decodificar_polilinea

ESTATICO = Path(__file__).resolve().parents[1] / "static"
PLAN = ESTATICO / "demo" / "plan.json"
SALIDA = ESTATICO / "portada" / "viaje.json"
OSM = Path("/tmp/osm/osm.json")
CAJA = (20.632, -103.428, 20.702, -103.328)  # sur, oeste, norte, este
ANCHO = 1000.0

_BB = "({},{},{},{})".format(*CAJA)
CONSULTA = f"""[out:json][timeout:60];(
way["highway"~"^(motorway|trunk|primary|secondary|tertiary)$"]{_BB};
way["railway"~"^(light_rail|subway)$"]{_BB};
way["leisure"="park"]["name"]{_BB};
);out tags geom;"""

COLOR_TREN = {"Línea 1": "#e4002b", "Línea 2": "#00843d", "Línea 3": "#e6007e"}


def bajar_osm():
    datos = urllib.parse.urlencode({"data": CONSULTA}).encode()
    pedido = urllib.request.Request(
        "https://overpass-api.de/api/interpreter",
        data=datos,
        headers={"User-Agent": "dia-resuelto-hackathon/1.0"},
    )
    OSM.parent.mkdir(parents=True, exist_ok=True)
    OSM.write_bytes(urllib.request.urlopen(pedido, timeout=90).read())


SUR, OESTE, NORTE, ESTE = CAJA
LAT0 = math.radians((SUR + NORTE) / 2)
ESCALA = ANCHO / ((ESTE - OESTE) * math.cos(LAT0))
ALTO = round((NORTE - SUR) * ESCALA, 1)


def proyectar(lat, lon):
    return ((lon - OESTE) * math.cos(LAT0) * ESCALA, (NORTE - lat) * ESCALA)


def _distancia_a_segmento(p, a, b):
    (x, y), (x1, y1), (x2, y2) = p, a, b
    dx, dy = x2 - x1, y2 - y1
    if dx == dy == 0:
        return math.hypot(x - x1, y - y1)
    t = max(0, min(1, ((x - x1) * dx + (y - y1) * dy) / (dx * dx + dy * dy)))
    return math.hypot(x - (x1 + t * dx), y - (y1 + t * dy))


def simplificar(puntos, tolerancia):
    """Douglas-Peucker: quita puntos que casi no cambian la forma."""
    if len(puntos) < 3:
        return puntos
    lejos, indice = 0.0, 0
    for i in range(1, len(puntos) - 1):
        d = _distancia_a_segmento(puntos[i], puntos[0], puntos[-1])
        if d > lejos:
            lejos, indice = d, i
    if lejos <= tolerancia:
        return [puntos[0], puntos[-1]]
    return simplificar(puntos[: indice + 1], tolerancia)[:-1] + simplificar(
        puntos[indice:], tolerancia
    )


def trazo(puntos, cerrar=False):
    if len(puntos) < 2:
        return ""
    partes = [f"M{puntos[0][0]:.1f} {puntos[0][1]:.1f}"]
    partes += [f"L{x:.1f} {y:.1f}" for x, y in puntos[1:]]
    return "".join(partes) + ("Z" if cerrar else "")


def capas_osm():
    datos = json.loads(OSM.read_text(encoding="utf-8"))
    calles = {"grande": [], "media": [], "chica": []}
    tren, parques = {}, []
    clase = {
        "motorway": "grande",
        "trunk": "grande",
        "primary": "grande",
        "secondary": "media",
        "tertiary": "chica",
    }
    tolerancia = {"grande": 0.6, "media": 0.8, "chica": 1.2}
    for e in datos["elements"]:
        etiquetas = e.get("tags", {})
        puntos = [proyectar(g["lat"], g["lon"]) for g in e.get("geometry", [])]
        if "highway" in etiquetas:
            c = clase[etiquetas["highway"]]
            calles[c].append(trazo(simplificar(puntos, tolerancia[c])))
        elif "railway" in etiquetas:
            nombre = etiquetas.get("name", "")
            linea = next((k for k in COLOR_TREN if k in nombre), None)
            if linea:
                tren.setdefault(linea, []).append(trazo(simplificar(puntos, 0.6)))
        elif etiquetas.get("leisure") == "park" and len(puntos) > 3:
            parques.append(trazo(simplificar(puntos, 1.0), cerrar=True))
    return (
        {k: "".join(v) for k, v in calles.items()},
        [{"linea": k, "color": COLOR_TREN[k], "d": "".join(v)} for k, v in tren.items()],
        "".join(parques),
    )


def minutos(iso):
    t = datetime.fromisoformat(iso)
    return t.hour * 60 + t.minute + t.second / 60


def tramos_del_plan(plan):
    """Cada paso del itinerario como trazo (camión o caminata) con su hora."""
    pasos = []
    for item in plan["itinerario"]:
        if item["tipo"] != "tramo":
            continue
        for p in item["pasos"]:
            puntos = [proyectar(lat, lon) for lat, lon in decodificar_polilinea(p["geometria"])]
            ruta = p.get("ruta") or {}
            pasos.append(
                {
                    "modo": p["modo"],
                    "ruta": ruta.get("corta"),
                    "color": ruta.get("color"),
                    "sube": (p.get("sube_en") or {}).get("nombre"),
                    "baja": (p.get("baja_en") or {}).get("nombre"),
                    "sale": round(minutos(p["sale"]), 2),
                    "llega": round(minutos(p["llega"]), 2),
                    "metros": round(p.get("distancia_m") or 0),
                    "d": trazo(simplificar(puntos, 0.15)),
                }
            )
    return pasos


def main():
    if "--bajar" in sys.argv or not OSM.exists():
        bajar_osm()
    plan = json.loads(PLAN.read_text(encoding="utf-8"))
    calles, tren, parques = capas_osm()
    o = plan["origen"]
    lugares = [{"nombre": "Casa", "tipo": "casa", "xy": proyectar(o["lat"], o["lon"])}]
    for t in plan["tareas"]:
        lugares.append(
            {
                "nombre": t["lugar"]["nombre"],
                "tipo": "tarea",
                "xy": proyectar(t["lugar"]["lat"], t["lugar"]["lon"]),
            }
        )
    for lugar in lugares:
        lugar["xy"] = [round(v, 1) for v in lugar["xy"]]
    viaje = {
        "ancho": ANCHO,
        "alto": ALTO,
        "calles": calles,
        "tren": tren,
        "parques": parques,
        "tramos": tramos_del_plan(plan),
        "lugares": lugares,
        "mensaje": plan.get("mensaje_original", ""),
        "creditos": "Mapa © colaboradores de OpenStreetMap",
    }
    SALIDA.parent.mkdir(parents=True, exist_ok=True)
    SALIDA.write_text(json.dumps(viaje, ensure_ascii=False, separators=(",", ":")), "utf-8")
    print(SALIDA, f"{SALIDA.stat().st_size / 1024:.0f} KB")
    guardar_qr()


URL_PUBLICA = "https://mivuelta.aiautomatorsmx.com/"
QR = ESTATICO / "portada" / "qr-app.svg"


def guardar_qr():
    """QR para abrir la app desde la computadora con el celular."""
    from reportlab.graphics import renderSVG

    from app.salida.pdf import codigo_qr

    renderSVG.drawToFile(codigo_qr(URL_PUBLICA, 132), str(QR))
    print(QR)


if __name__ == "__main__":
    main()

"""Agente que prepara tareas y tiempos de viaje entre ubicaciones."""

import re
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from math import asin, cos, radians, sin, sqrt
from zoneinfo import ZoneInfo

from app.config import CENTRO_ZMG, ZONA_HORARIA, modo_demo
from app.grafo.tipos import Pendiente
from app.herramientas.otp import planear_viaje
from app.plan import Lugar, Tarea, cargar_plan_demo


def _iso_hora(fecha: str, hora: str) -> str:
    """Forma una hora local ISO con el desplazamiento vigente en Guadalajara."""
    return (
        datetime.fromisoformat(f"{fecha}T{hora}:00")
        .replace(tzinfo=ZoneInfo(ZONA_HORARIA))
        .isoformat(timespec="seconds")
    )


def _distancia_km(a: tuple[float, float], b: tuple[float, float]) -> float:
    """Calcula distancia geodésica aproximada entre dos coordenadas."""
    lat1, lon1, lat2, lon2 = map(radians, (*a, *b))
    valor = sin((lat2 - lat1) / 2) ** 2
    valor += cos(lat1) * cos(lat2) * sin((lon2 - lon1) / 2) ** 2
    return 6371 * 2 * asin(sqrt(valor))


def _tarea(pendiente: Pendiente, lugar, fecha: str) -> Tarea:
    """Copia al contrato del plan los datos interpretados del pendiente."""
    fija = _iso_hora(fecha, pendiente.hora_fija) if pendiente.hora_fija else None
    limite = _iso_hora(fecha, pendiente.hora_limite) if pendiente.hora_limite else None
    return Tarea(
        id=pendiente.id,
        descripcion=pendiente.descripcion,
        tipo=pendiente.tipo,
        hora_fija=fija,
        duracion_min=pendiente.duracion_min,
        lugar=lugar,
        que_llevar=pendiente.que_llevar,
        despues_de=pendiente.despues_de,
        hora_limite=limite,
    )


def _hora_referencia(
    fecha: str, estado: dict, pendientes: list[Pendiente]
) -> datetime:
    """Elige la hora dicha o una referencia razonable para consultar OTP."""
    dicha = estado.get("hora_salida")
    if dicha:
        return datetime.fromisoformat(_iso_hora(fecha, dicha))
    fijas = [p.hora_fija for p in pendientes if p.hora_fija]
    if fijas:
        primera = min(fijas)
        momento = datetime.fromisoformat(_iso_hora(fecha, primera))
        return momento - timedelta(minutes=60)
    return datetime.fromisoformat(_iso_hora(fecha, "08:00"))


def nodo(estado) -> dict:
    """Construye las tareas y la matriz de tiempos entre lugares ubicados."""
    if modo_demo():
        plan = cargar_plan_demo()
        ids = ["origen", *(t.id for t in plan.tareas)]
        matriz = {
            origen: {
                destino: 0 if origen == destino else 20 + 7 * abs(i - j)
                for j, destino in enumerate(ids)
            }
            for i, origen in enumerate(ids)
        }
        return {
            "tareas": plan.tareas,
            "matriz": matriz,
            "supuestos": [],
            "notas": ["Calculé trayectos de ejemplo entre tus lugares."],
        }

    fecha = estado["fecha"]
    pendientes = estado.get("pendientes", [])
    salida = _hora_referencia(fecha, estado, pendientes)
    lugares = estado.get("lugares", {})
    tareas = []
    supuestos = []
    for pendiente in pendientes:
        lugar = lugares.get(pendiente.id)
        if lugar is None:
            lugar = Lugar(
                nombre=pendiente.nombre_lugar,
                direccion="",
                lat=CENTRO_ZMG[0],
                lon=CENTRO_ZMG[1],
                fuente="supuesto",
                horario=None,
            )
            nombre = re.sub(
                r"\bt\d+\b",
                "esta vuelta",
                pendiente.nombre_lugar,
                flags=re.IGNORECASE,
            )
            supuestos.append(
                f"No se ubicó {nombre}; falta confirmar su dirección."
            )
        tareas.append(_tarea(pendiente, lugar, fecha))
    puntos = {"origen": lugares["origen"]} if "origen" in lugares else {}
    puntos.update({t.id: t.lugar for t in tareas if t.id in lugares})
    ids = list(puntos)
    pares = [(a, b) for a in ids for b in ids if a != b]

    def consultar(par):
        a, b = par
        punto_a, punto_b = puntos[a], puntos[b]
        coords_a = (punto_a.lat, punto_a.lon)
        coords_b = (punto_b.lat, punto_b.lon)
        tramo = planear_viaje(coords_a, coords_b, salida)
        if tramo is not None:
            return par, tramo.duracion_min, None
        estimado = round(_distancia_km(coords_a, coords_b) * 1.3 / 4.5 * 60)
        supuesto = (
            f"Sin ruta OTP de {punto_a.nombre} a {punto_b.nombre}; "
            "tiempo estimado caminando a 4.5 km/h por distancia × 1.3."
        )
        return par, estimado, supuesto

    with ThreadPoolExecutor(max_workers=6) as pool:
        resultados = list(pool.map(consultar, pares))
    matriz = {ident: {ident: 0} for ident in ids}
    for (a, b), minutos, supuesto in resultados:
        matriz[a][b] = minutos
        if supuesto:
            supuestos.append(supuesto)
    return {
        "tareas": tareas,
        "matriz": matriz,
        "supuestos": supuestos,
        "notas": [
            f"Calculé {len(pares)} trayectos en transporte público entre tus lugares."
        ],
    }

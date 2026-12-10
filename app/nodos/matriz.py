"""Agente que prepara tareas y tiempos de viaje entre ubicaciones."""

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from math import asin, cos, radians, sin, sqrt

from app.config import ZONA_HORARIA, modo_demo
from app.grafo.tipos import Pendiente
from app.herramientas.otp import planear_viaje
from app.plan import Tarea, cargar_plan_demo
from zoneinfo import ZoneInfo


def _iso_hora(fecha: str, hora: str) -> str:
    """Forma una hora local ISO con el desplazamiento vigente en Guadalajara."""
    return datetime.fromisoformat(f"{fecha}T{hora}:00").replace(
        tzinfo=ZoneInfo(ZONA_HORARIA)
    ).isoformat(timespec="seconds")


def _distancia_km(a: tuple[float, float], b: tuple[float, float]) -> float:
    """Calcula distancia geodésica aproximada entre dos coordenadas."""
    lat1, lon1, lat2, lon2 = map(radians, (*a, *b))
    valor = sin((lat2 - lat1) / 2) ** 2 + cos(lat1) * cos(lat2) * sin(
        (lon2 - lon1) / 2
    ) ** 2
    return 6371 * 2 * asin(sqrt(valor))


def _tarea(pendiente: Pendiente, lugar, fecha: str) -> Tarea:
    fija = _iso_hora(fecha, pendiente.hora_fija) if pendiente.hora_fija else None
    return Tarea(
        id=pendiente.id,
        descripcion=pendiente.descripcion,
        tipo=pendiente.tipo,
        hora_fija=fija,
        duracion_min=pendiente.duracion_min,
        lugar=lugar,
        que_llevar=pendiente.que_llevar,
    )


def nodo(estado) -> dict:
    """Construye las tareas del plan y una matriz de tiempos de viaje."""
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
        return {"tareas": plan.tareas, "matriz": matriz, "supuestos": []}

    fecha = estado["fecha"]
    salida = datetime.fromisoformat(
        _iso_hora(fecha, estado["hora_salida"])
    )
    lugares = estado.get("lugares", {})
    pendientes = estado.get("pendientes", [])
    tareas = [_tarea(p, lugares[p.id], fecha) for p in pendientes]
    puntos = {"origen": lugares["origen"]}
    puntos.update({t.id: t.lugar for t in tareas})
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
    supuestos = []
    for (a, b), minutos, supuesto in resultados:
        matriz[a][b] = minutos
        if supuesto:
            supuestos.append(supuesto)
    return {"tareas": tareas, "matriz": matriz, "supuestos": supuestos}

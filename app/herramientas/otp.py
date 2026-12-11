"""Cliente pequeño para consultar rutas de transporte público en OTP."""

import os
from datetime import UTC, datetime
from zoneinfo import ZoneInfo

import httpx

from app.config import ZONA_HORARIA
from app.plan import ParadaTransporte, Paso, Ruta, Tramo

TARIFA_MXN = 9.5  # fare_attributes.txt del GTFS, corte 2026-12-04.
_CONSULTA = """
query Ruta($from: InputCoordinates!, $to: InputCoordinates!, $date: String!,
           $time: String!, $arriveBy: Boolean!) {
  plan(from: $from, to: $to, date: $date, time: $time,
       arriveBy: $arriveBy, numItineraries: 5) {
    itineraries {
      startTime endTime duration walkDistance
      legs {
        mode startTime endTime distance
        from { name lat lon stop { gtfsId code } }
        to { name lat lon stop { gtfsId code } }
        headsign
        trip { tripHeadsign }
        route { shortName longName color agency { gtfsId } }
        legGeometry { points }
      }
    }
  }
}
"""


def _iso(milisegundos: int) -> str:
    """Convierte la marca temporal de OTP a la zona del proyecto."""
    instante = datetime.fromtimestamp(milisegundos / 1000, UTC)
    return instante.astimezone(ZoneInfo(ZONA_HORARIA)).isoformat(timespec="seconds")


def minutos(desde: tuple[float, float], hasta: tuple[float, float], cuando: datetime) -> int | None:
    """Devuelve los minutos de la ruta más rápida, o None si no hay ruta."""
    tramo = planear_viaje(desde, hasta, cuando)
    return tramo.duracion_min if tramo else None


def _modo(paso: dict) -> str:
    modo = paso.get("mode", "")
    if modo == "WALK":
        return "caminar"
    agencia = ((paso.get("route") or {}).get("agency") or {}).get("gtfsId", "")
    codigo = agencia.rsplit(":", 1)[-1]
    if codigo in {"MM", "MMP", "MMA"}:
        return "macro"
    if codigo == "MT":
        return "tren"
    if codigo == "ME":
        return "electrico"
    if modo in {"RAIL", "TRAM"}:
        return "tren"
    return "camion"


def _parada(datos: dict) -> ParadaTransporte:
    """Convierte un extremo de paso al modelo del contrato."""
    return ParadaTransporte(
        nombre=datos.get("name") or "",
        lat=datos.get("lat") or 0.0,
        lon=datos.get("lon") or 0.0,
        parada_id=((datos.get("stop") or {}).get("gtfsId") or ""),
        codigo=(datos.get("stop") or {}).get("code") or None,
    )


def _convertir(pasos: list[dict]) -> tuple[list[Paso], int]:
    resultado = []
    transportes = 0
    for original in pasos:
        modo = _modo(original)
        vehicular = modo != "caminar"
        ruta_otp = original.get("route") or {}
        ruta = None
        if vehicular:
            transportes += 1
            corta = ruta_otp.get("shortName") or ruta_otp.get("longName") or ""
            nombre = ruta_otp.get("longName") or ruta_otp.get("shortName") or ""
            ruta = Ruta(
                corta=corta,
                nombre=nombre,
                color="#" + (ruta_otp.get("color") or "4C8D2B").lstrip("#"),
            )
        resultado.append(
            Paso(
                modo=modo,
                letrero=(
                    original.get("headsign")
                    or (original.get("trip") or {}).get("tripHeadsign")
                    or None
                ),
                ruta=ruta,
                sube_en=_parada(original.get("from") or {}) if vehicular else None,
                baja_en=_parada(original.get("to") or {}) if vehicular else None,
                sale=_iso(original["startTime"]),
                llega=_iso(original["endTime"]),
                distancia_m=original.get("distance") or 0.0,
                geometria=(original.get("legGeometry") or {}).get("points") or "",
            )
        )
    return resultado, transportes


def planear_viaje(
    desde: tuple[float, float],
    hasta: tuple[float, float],
    cuando: datetime,
    llegar_antes: bool = False,
    client=None,
) -> Tramo | None:
    """Consulta OTP y escoge la ruta apropiada para la hora solicitada."""
    zona = ZoneInfo(ZONA_HORARIA)
    local = cuando.replace(tzinfo=zona) if cuando.tzinfo is None else cuando.astimezone(zona)
    cliente = client or httpx.Client(timeout=20.0)
    propio = client is None
    try:
        respuesta = cliente.post(
            os.getenv("OTP_URL", "http://127.0.0.1:8090/otp/gtfs/v1"),
            json={
                "query": _CONSULTA,
                "variables": {
                    "from": {"lat": desde[0], "lon": desde[1]},
                    "to": {"lat": hasta[0], "lon": hasta[1]},
                    "date": local.date().isoformat(),
                    "time": local.strftime("%H:%M"),
                    "arriveBy": llegar_antes,
                },
            },
            timeout=20.0,
        )
        respuesta.raise_for_status()
        datos = respuesta.json()
    finally:
        if propio:
            cliente.close()
    if datos.get("errors"):
        # Un error de la consulta no es "sin ruta": que se note y que LangGraph reintente.
        raise RuntimeError(f"OTP respondió con error: {datos['errors'][0].get('message', '')}")
    itinerarios = ((datos.get("data") or {}).get("plan") or {}).get("itineraries") or []
    if not itinerarios:
        return None
    elegido = (
        max(itinerarios, key=lambda i: i["startTime"])
        if llegar_antes
        else min(itinerarios, key=lambda i: i["endTime"])
    )
    pasos, transportes = _convertir(elegido.get("legs", []))
    sale = _iso(elegido["startTime"])
    llega = _iso(elegido["endTime"])
    return Tramo(
        tipo="tramo",
        desde="",
        hasta="",
        sale=sale,
        llega=llega,
        duracion_min=max(0, round(elegido["duration"] / 60)),
        costo_mxn=TARIFA_MXN * transportes,
        transbordos=max(0, transportes - 1),
        pasos=pasos,
    )

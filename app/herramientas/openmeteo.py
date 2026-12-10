"""Cliente de pronóstico horario de Open-Meteo."""

from datetime import datetime
from zoneinfo import ZoneInfo

import httpx

from app.config import ZONA_HORARIA
from app.plan import HoraClima

_URL = "https://api.open-meteo.com/v1/forecast"


def pronostico(
    fecha: str,
    lat: float,
    lon: float,
    client: httpx.Client | None = None,
) -> list[HoraClima]:
    """Obtiene las horas disponibles entre las 07:00 y las 21:00 locales."""
    datetime.strptime(fecha, "%Y-%m-%d")
    propio = client is None
    http = client or httpx.Client(timeout=15.0)
    try:
        respuesta = http.get(
            _URL,
            params={
                "latitude": lat,
                "longitude": lon,
                "hourly": "temperature_2m,precipitation_probability,weather_code",
                "timezone": ZONA_HORARIA,
                "start_date": fecha,
                "end_date": fecha,
            },
            timeout=15.0,
        )
        respuesta.raise_for_status()
        datos = respuesta.json().get("hourly", {})
        horas = datos.get("time", [])
        temperaturas = datos.get("temperature_2m", [])
        lluvias = datos.get("precipitation_probability", [])
        codigos = datos.get("weather_code", [])
        clima = []
        for indice, valor in enumerate(horas):
            hora = datetime.fromisoformat(valor)
            if not 7 <= hora.hour <= 21:
                continue
            if indice >= len(temperaturas) or indice >= len(lluvias):
                continue
            if indice >= len(codigos):
                continue
            clima.append(
                HoraClima(
                    hora=hora.replace(tzinfo=ZoneInfo(ZONA_HORARIA)).isoformat(),
                    temp_c=float(temperaturas[indice]),
                    prob_lluvia=int(lluvias[indice] or 0),
                    codigo=int(codigos[indice]),
                )
            )
        return clima
    finally:
        if propio:
            http.close()

"""Agente Meteorólogo: consulta Open-Meteo y deriva avisos sencillos."""

from app import config
from app.herramientas.openmeteo import pronostico
from app.plan import cargar_plan_demo


def nodo(estado) -> dict:
    """Devuelve el pronóstico del día y avisos de lluvia o temperatura."""
    p = cargar_plan_demo()
    if config.modo_demo():
        return {
            "clima": p.clima,
            "avisos": p.avisos,
            "notas": [_nota(p.clima)],
        }
    clima = []
    for _ in range(3):
        try:
            clima = pronostico(estado["fecha"], *config.CENTRO_ZMG)
            break
        except Exception:
            continue
    if not clima:
        return {
            "clima": [],
            "avisos": ["No encontré pronóstico del clima para esa fecha."],
            "notas": ["No encontré el pronóstico del clima"],
        }

    avisos = []
    lluvias = [dato for dato in clima if dato.prob_lluvia >= 40]
    if lluvias:
        primera = min(lluvias, key=lambda dato: dato.hora)
        maxima = max(dato.prob_lluvia for dato in clima)
        avisos.append(
            f"Lleva paraguas a partir de las {primera.hora[11:16]} ({maxima} % de lluvia)."
        )
    maxima_temp = max(dato.temp_c for dato in clima)
    if maxima_temp >= 30:
        avisos.append(f"Hará calor ({maxima_temp:g} °C): lleva agua.")
    temprano = next((dato for dato in clima if dato.hora[11:13] == "07"), None)
    if temprano and temprano.temp_c <= 10:
        avisos.append(f"Temprano hace frío ({temprano.temp_c:g} °C): lleva suéter.")
    return {"clima": clima, "avisos": avisos, "notas": [_nota(clima)]}


def _nota(clima) -> str:
    """Resume temperatura y lluvia en una frase breve."""
    if not clima:
        return "No encontré el pronóstico del clima"
    minima = min(dato.temp_c for dato in clima)
    maxima = max(dato.temp_c for dato in clima)
    lluvia = max(dato.prob_lluvia for dato in clima)
    cierre = "con lluvia" if lluvia >= 40 else "sin lluvia"
    return f"Mañana: de {minima:g} a {maxima:g} °C, {cierre}"

"""Funciones para mostrar textos del plan de forma clara a las personas."""

import re


def humanizar(texto: str, tareas) -> str:
    """Cambia ids de tareas por descripciones y elimina jerga técnica frecuente."""
    descripciones = {}
    for tarea in tareas:
        ident = tarea.get("id") if isinstance(tarea, dict) else tarea.id
        descripcion = (
            tarea.get("descripcion") if isinstance(tarea, dict) else tarea.descripcion
        )
        descripciones[ident] = descripcion
    limpio = re.sub(
        r"\bt\d+\b",
        lambda coincidencia: descripciones.get(coincidencia.group(), coincidencia.group()),
        texto,
    )
    limpio = re.sub(r"\bOTP\b", "el sistema de rutas", limpio)
    limpio = re.sub(r"\bGTFS\b", "los datos de transporte", limpio)
    limpio = re.sub(r"\s+", " ", limpio)
    return limpio.strip()

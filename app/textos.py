"""Funciones para mostrar textos del plan de forma clara a las personas."""

import re


def humanizar(texto: str, tareas) -> str:
    """Cambia ids de tareas por descripciones y elimina jerga técnica frecuente."""
    descripciones = {}
    for tarea in tareas:
        ident = tarea.get("id") if isinstance(tarea, dict) else tarea.id
        descripcion = tarea.get("descripcion") if isinstance(tarea, dict) else tarea.descripcion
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


_CASA = re.compile(
    r"^(?:(?:mi|tu|su|la|el)\s+)?(?:casa|domicilio|depa|departamento|hogar)$", re.IGNORECASE
)
_LUGAR_CON_NUMERO = re.compile(
    r"\b(?:cl[ií]nica|umf|hgz|hgr|hospital|unidad|sucursal|m[oó]dulo|escuela|primaria|"
    r"secundaria|preparatoria|prepa|cbtis|cetis|conalep|consultorio|local|oficina|"
    r"agencia|centro\s+de\s+salud|n[uú]mero|no\.?|n°|#)\s*(?:n[oº°]\.?\s*|#\s*)?(\d{1,4})\b",
    re.IGNORECASE,
)


def es_casa(texto: str | None) -> bool:
    """True si el origen es la casa de la persona sin una dirección («mi casa», «casa», vacío)."""
    limpio = " ".join((texto or "").split()).strip(" .,")
    return not limpio or bool(_CASA.match(limpio))


def numeros_de_lugar(texto: str) -> set[str]:
    """Números que identifican al lugar («clínica 46», «UMF 12», «sucursal 3»).

    No incluye números de casa ni códigos postales: esos no nombran al lugar.
    """
    return {m.group(1).lstrip("0") or "0" for m in _LUGAR_CON_NUMERO.finditer(texto or "")}


def coincide_numero(texto_buscado: str, encontrado: str) -> bool:
    """El resultado debe traer el mismo número que nombra al lugar, si lo hay."""
    numeros = numeros_de_lugar(texto_buscado)
    if not numeros:
        return True
    presentes = {n.lstrip("0") or "0" for n in re.findall(r"\d+", encontrado or "")}
    return bool(numeros & presentes)

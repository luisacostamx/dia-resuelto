"""Configuración compartida."""

import os

ZONA_HORARIA = os.getenv("ZONA_HORARIA", "America/Mexico_City")
# Centro aproximado de la ZMG: se usa para el clima y para acotar búsquedas.
CENTRO_ZMG = (20.6736, -103.3440)
# Caja de la ZMG para Nominatim: oeste, norte, este, sur.
CAJA_ZMG = (-103.62, 20.85, -103.15, 20.40)


def modo_demo() -> bool:
    """MODO_DEMO=1 hace que cada nodo regrese datos del ejemplo, sin red ni IA."""
    return os.getenv("MODO_DEMO", "0") == "1"

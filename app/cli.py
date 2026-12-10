"""Interfaz de línea de comandos."""

import sys

from app.ejecutar import planear


def main():
    mensaje = " ".join(sys.argv[1:]).strip()
    if not mensaje:
        raise SystemExit('Uso: python -m app.cli "mensaje"')

    def evento(nodo, resumen, duracion):
        print(f"{nodo} ({duracion:.2f}s): {resumen}")

    _, carpeta = planear(mensaje, evento)
    for nombre in ("plan.json", "dia.pdf", "dia.ics"):
        print(carpeta / nombre)


if __name__ == "__main__":
    main()

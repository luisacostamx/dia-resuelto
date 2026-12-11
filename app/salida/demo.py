"""Regenera el PDF y el .ics del modo demo (app/static/demo/) a partir de su plan.json.

Uso: uv run python -m app.salida.demo
"""

import json
from pathlib import Path

from app.plan import Plan
from app.salida.ics import generar_ics
from app.salida.pdf import generar_pdf

DEMO = Path(__file__).resolve().parents[1] / "static" / "demo"


def main():
    plan = Plan.model_validate(json.loads((DEMO / "plan.json").read_text(encoding="utf-8")))
    generar_pdf(plan, DEMO / "dia.pdf")
    generar_ics(plan, DEMO / "dia.ics")
    print(DEMO / "dia.pdf")
    print(DEMO / "dia.ics")


if __name__ == "__main__":
    main()

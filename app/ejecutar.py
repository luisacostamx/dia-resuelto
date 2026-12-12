"""Ejecución y persistencia de artefactos del plan."""

import inspect
import time
import uuid
from pathlib import Path

from app.grafo.construir import construir_grafo
from app.grafo.estado import Estado
from app.plan import Plan, cargar_plan_demo
from app.salida.ics import generar_ics
from app.salida.pdf import generar_pdf

ROOT = Path(__file__).resolve().parents[1]


def planear(
    mensaje: str, al_evento=None, origen: str | None = None, id_: str | None = None
) -> tuple[Plan, Path]:
    p = cargar_plan_demo()
    grafo = construir_grafo()
    estado: Estado = {"mensaje": mensaje, "lugares": {}, "intentos": 0}
    if origen and origen.strip():
        estado["origen_guardado"] = origen.strip()
    inicio = time.monotonic()
    plan_final = None
    for update in grafo.stream(estado, stream_mode="updates"):
        ahora = time.monotonic()
        for nodo, salida in update.items():
            if nodo == "armar" and isinstance(salida, dict):
                plan_final = salida.get("plan")
            if al_evento:
                nota = " ".join(salida.get("notas", [])) if isinstance(salida, dict) else ""
                try:
                    parametros = inspect.signature(al_evento).parameters.values()
                    acepta_nota = any(
                        parametro.name == "nota" or parametro.kind == inspect.Parameter.VAR_KEYWORD
                        for parametro in parametros
                    )
                except (TypeError, ValueError):
                    acepta_nota = False
                argumentos = (nodo, str(salida)[:180], ahora - inicio)
                if acepta_nota:
                    al_evento(*argumentos, nota=nota)
                else:
                    al_evento(*argumentos)
        inicio = ahora
    plan = plan_final or p.model_copy(update={"mensaje_original": mensaje})
    # Misma id que el trabajo de la web: así un plan compartido se encuentra tras un reinicio.
    carpeta = ROOT / "salidas" / (id_ or uuid.uuid4().hex[:12])
    carpeta.mkdir(parents=True, exist_ok=True)
    (carpeta / "plan.json").write_text(plan.model_dump_json(indent=2), encoding="utf-8")
    generar_pdf(plan, carpeta / "dia.pdf")
    generar_ics(plan, carpeta / "dia.ics")
    return plan, carpeta

"""Evalúa la interpretación y planeación con mensajes variados de la ZMG."""

import argparse
import json
import os
import re
import sys
import time
import unicodedata
from datetime import datetime
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
CASOS = RAIZ / "evals" / "casos.json"
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))

from app.grafo.construir import construir_grafo  # noqa: E402


def _texto(objeto):
    """Devuelve texto de modelos Pydantic o diccionarios."""
    if hasattr(objeto, "model_dump"):
        return objeto.model_dump()
    return objeto


def revisar(caso: dict, interpretacion: dict, plan: dict) -> list[str]:
    """Compara las propiedades esperadas con la salida simulada o real."""
    fallas = []
    pendientes = [_texto(p) for p in interpretacion.get("pendientes", [])]
    if len(pendientes) != caso["n_pendientes"]:
        fallas.append(f"vueltas: esperaba {caso['n_pendientes']}, recibí {len(pendientes)}")

    for fragmento, hora in caso["fijas"].items():
        coincide = any(
            fragmento.casefold() in p["descripcion"].casefold() and p.get("hora_fija") == hora
            for p in pendientes
        )
        if not coincide:
            fallas.append(f"fija {fragmento} a {hora}")
    if interpretacion.get("regresa_a_origen") != caso["regresa"]:
        fallas.append(f"regreso: esperaba {caso['regresa']}")
    for texto in caso["con_limite"]:
        if not any(
            texto.casefold() in p["descripcion"].casefold() and p.get("hora_limite")
            for p in pendientes
        ):
            fallas.append(f"falta límite en {texto}")
    for texto in caso["genericos"]:
        if not any(
            texto.casefold() in p["lugar_texto"].casefold() and p.get("generico")
            for p in pendientes
        ):
            fallas.append(f"lugar genérico no marcado: {texto}")

    tareas = [_texto(t) for t in plan.get("tareas", [])]
    orden = plan.get("orden", [])
    posiciones = {ident: indice for indice, ident in enumerate(orden)}
    for antes, despues in caso["orden_relativo"]:
        # Se busca en la descripción y en el lugar («Dejar medicina» va a «casa de tu tía»),
        # y una misma vuelta no cuenta para los dos lados.
        def _sin_acentos(texto):
            normal = unicodedata.normalize("NFKD", texto.casefold())
            return "".join(c for c in normal if not unicodedata.combining(c))

        def _texto_tarea(t):
            lugar = _texto(t.get("lugar", {}))
            return _sin_acentos(f"{t['descripcion']} {lugar.get('nombre', '')}")

        b = next((t for t in tareas if _sin_acentos(despues) in _texto_tarea(t)), None)
        a = next(
            (t for t in tareas if _sin_acentos(antes) in _texto_tarea(t) and t is not b),
            None,
        )
        if not a or not b or posiciones.get(a["id"], -1) >= posiciones.get(b["id"], -1):
            fallas.append(f"orden relativo: {antes} antes que {despues}")

    problemas = _texto(plan.get("verificacion", {})).get("problemas", [])
    no_encontrados = sum(
        1 for problema in problemas if _texto(problema).get("tipo") == "lugar_no_encontrado"
    )
    if no_encontrados > caso["no_encontrados_max"]:
        nombres = [
            str(_texto(problema).get("detalle", ""))
            for problema in problemas
            if _texto(problema).get("tipo") == "lugar_no_encontrado"
        ]
        fallas.append(f"lugares no encontrados: {no_encontrados} ({'; '.join(nombres)})")

    textos_persona = list(plan.get("avisos", [])) + list(plan.get("supuestos", []))
    textos_persona += list(plan.get("notas", [])) + list(interpretacion.get("supuestos", []))
    textos_persona += [
        campo
        for item in plan.get("plan_b", [])
        for campo in (_texto(item).get("si", ""), _texto(item).get("entonces", ""))
    ]
    textos_con_id = [
        str(texto)
        for texto in textos_persona
        if re.search(r"\bt\d+\b", str(texto))  # minúscula: «T18» es una ruta real
    ]
    if textos_con_id:
        fallas.append("texto con id interno: " + " | ".join(textos_con_id))
    return fallas


def _correr(caso: dict):
    """Corre un mensaje por el grafo real y conserva sus resultados evaluables."""
    inicio = time.perf_counter()
    actual = {}
    eventos = construir_grafo().stream(
        {"mensaje": caso["mensaje"], "intentos": 0},
        stream_mode="updates",
    )
    for evento in eventos:
        for _nombre, campos in evento.items():
            for clave, valor in campos.items():
                if clave == "notas":
                    actual.setdefault("notas", []).extend(valor)
                else:
                    actual[clave] = valor
    duracion = time.perf_counter() - inicio
    interpretacion = {
        clave: actual.get(clave)
        for clave in ("pendientes", "regresa_a_origen", "supuestos", "notas")
    }
    plan = actual["plan"].model_dump()
    plan["orden"] = actual.get("orden", [])
    plan["notas"] = actual.get("notas", [])
    return interpretacion, plan, duracion


def main():
    """Ejecuta todos los casos o uno y guarda un reporte Markdown."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--caso", type=int, help="número de caso, empezando en 1")
    argumentos = parser.parse_args()
    os.environ["MODO_DEMO"] = "0"
    casos = json.loads(CASOS.read_text(encoding="utf-8"))
    seleccion = list(enumerate(casos, start=1))
    if argumentos.caso is not None:
        seleccion = [(n, c) for n, c in seleccion if n == argumentos.caso]
        if not seleccion:
            parser.error("el caso debe estar entre 1 y el total")

    filas = []
    detalles = []
    for numero, caso in seleccion:
        inicio = time.perf_counter()
        plan = {}
        try:
            interpretacion, plan, segundos = _correr(caso)
            fallas = revisar(caso, interpretacion, plan)
        except Exception as exc:
            segundos = time.perf_counter() - inicio
            fallas = [f"excepción: {type(exc).__name__}: {exc}"]
        estado = "OK" if not fallas else "FALLA"
        filas.append((numero, estado, segundos, "; ".join(fallas)))
        tareas = [_texto(t).get("descripcion", "") for t in plan.get("tareas", [])]
        lugares = {
            _texto(t).get("id"): _texto(t).get("lugar", {}).get("nombre", "")
            for t in plan.get("tareas", [])
        }
        orden = [lugares.get(ident, "") for ident in plan.get("orden", [])]
        detalles.append(
            f"### Caso {numero}: {estado}\n\n"
            f"Mensaje: {caso['mensaje']}\n\n"
            f"Tiempo: {segundos:.2f} s\n\n"
            f"Vueltas: {', '.join(tareas) or 'sin salida'}\n\n"
            f"Orden: {' → '.join(orden) or 'sin salida'}\n\n"
            f"Resultado: {'Sin fallas.' if not fallas else '; '.join(fallas)}\n"
        )
    print("Caso | Estado | Tiempo | Detalle")
    print("---: | :--- | ---: | :---")
    for numero, estado, segundos, detalle in filas:
        print(f"{numero} | {estado} | {segundos:.2f} s | {detalle or '—'}")
    ahora = datetime.now().strftime("%Y-%m-%d-%H%M")
    destino = RAIZ / "evals" / "resultados" / f"{ahora}.md"
    destino.parent.mkdir(parents=True, exist_ok=True)
    contenido = ["# Evaluación Día resuelto", "", "| Caso | Estado | Tiempo |", "|---:|:---|---:|"]
    contenido.extend(f"| {n} | {e} | {s:.2f} s |" for n, e, s, _ in filas)
    contenido.extend(["", *detalles])
    destino.write_text("\n".join(contenido), encoding="utf-8")
    print(f"\nDetalle: {destino.relative_to(RAIZ)}")
    return 1 if any(estado != "OK" for _, estado, _, _ in filas) else 0


if __name__ == "__main__":
    raise SystemExit(main())

"""Adaptadores CLI para respuestas estructuradas; aún no los usa ningún nodo."""

import json
import os
import re
import subprocess
import tempfile

from pydantic import BaseModel


def extraer_json(texto: str) -> str:
    limpio = re.sub(r"```(?:json)?", "", texto).replace("```", "").strip()
    inicio = limpio.find("{")
    if inicio < 0:
        raise ValueError("No se encontró un objeto JSON")
    valor, _ = json.JSONDecoder().raw_decode(limpio[inicio:])
    return json.dumps(valor, ensure_ascii=False)


def _opencode(prompt: str) -> str:
    with tempfile.TemporaryDirectory() as directorio:
        proc = subprocess.run(
            [
                "opencode",
                "run",
                "-m",
                os.getenv("OPENCODE_MODEL", "opencode/big-pickle"),
                "--format",
                "json",
                prompt,
            ],
            cwd=directorio,
            capture_output=True,
            text=True,
            check=False,
        )
    textos = []
    for linea in proc.stdout.splitlines():
        try:
            evento = json.loads(linea)
        except json.JSONDecodeError:
            continue
        if evento.get("type") == "text":
            textos.append(evento.get("part", {}).get("text", ""))
        if evento.get("type") == "error":
            raise RuntimeError(
                evento.get("error", {}).get("data", {}).get("message", "Error de opencode")
            )
    if proc.returncode:
        raise RuntimeError(proc.stderr or "opencode falló")
    return "".join(textos)


def llamar_estructurado(system: str, usuario: str, modelo_salida: type[BaseModel]) -> BaseModel:
    prompt = f"{system}\n\n{usuario}"
    for intento in range(2):
        motor = os.getenv("LLM_BACKEND", "opencode")
        if motor == "opencode":
            texto = _opencode(prompt)
        elif motor == "claude_cli":
            resultado = subprocess.run(
                [
                    "claude",
                    "-p",
                    "--output-format",
                    "json",
                    "--json-schema",
                    json.dumps(modelo_salida.model_json_schema()),
                    "--system-prompt",
                    system,
                    "--tools",
                    "",
                    usuario,
                ],
                capture_output=True,
                text=True,
                check=True,
            )
            datos = json.loads(resultado.stdout)
            texto = json.dumps(datos.get("structured_output", datos.get("result", "")))
        else:
            raise ValueError(f"LLM_BACKEND no reconocido: {motor}")
        try:
            return modelo_salida.model_validate_json(extraer_json(texto))
        except (ValueError, Exception):
            if intento:
                raise
            prompt += "\nResponde únicamente con JSON válido del esquema solicitado."
    raise AssertionError("inalcanzable")

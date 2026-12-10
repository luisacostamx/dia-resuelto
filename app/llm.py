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
            timeout=int(os.getenv("OPENCODE_TIMEOUT_S", "180")),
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


def _prompt_opencode(system: str, usuario: str, modelo_salida: type[BaseModel]) -> str:
    """opencode no acepta un esquema aparte: va dentro del prompt, con ejemplo de forma."""
    esquema = json.dumps(modelo_salida.model_json_schema(), ensure_ascii=False)
    return (
        f"{system}\n\n"
        "FORMATO DE RESPUESTA (obligatorio): responde SOLO con un objeto JSON, sin texto "
        "antes ni después, que cumpla EXACTAMENTE este JSON Schema. Usa solo los campos "
        "definidos, con sus tipos (las listas son listas aunque tengan un elemento; los "
        "campos que pueden ser null se incluyen con null).\n"
        f"{esquema}\n\n"
        f"ENTRADA:\n{usuario}"
    )


def _claude_cli(system: str, usuario: str, modelo_salida: type[BaseModel]) -> str:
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
        timeout=int(os.getenv("CLAUDE_TIMEOUT_S", "180")),
    )
    datos = json.loads(resultado.stdout)
    return json.dumps(datos.get("structured_output") or datos.get("result", ""))


def llamar_estructurado(system: str, usuario: str, modelo_salida: type[BaseModel]) -> BaseModel:
    """Llama al motor configurado y valida la respuesta; un reintento con el error a la vista."""
    motor = os.getenv("LLM_BACKEND", "opencode")
    if motor not in {"opencode", "claude_cli"}:
        raise ValueError(f"LLM_BACKEND no reconocido: {motor}")
    prompt = _prompt_opencode(system, usuario, modelo_salida)
    for intento in range(2):
        if motor == "opencode":
            texto = _opencode(prompt)
        else:
            texto = _claude_cli(system, usuario, modelo_salida)
        try:
            return modelo_salida.model_validate_json(extraer_json(texto))
        except (ValueError, json.JSONDecodeError) as error:
            # pydantic.ValidationError hereda de ValueError.
            if intento:
                raise
            prompt += (
                "\n\nTu respuesta anterior NO cumplió el esquema. Errores:\n"
                f"{str(error)[:1500]}\n"
                "Corrige y responde de nuevo SOLO con el JSON válido."
            )
    raise AssertionError("inalcanzable")

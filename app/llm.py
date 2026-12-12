"""Adaptadores para respuestas estructuradas de modelos de lenguaje."""

import json
import os
import re
import subprocess
import tempfile
import threading

import httpx
from pydantic import BaseModel


class LimiteLLM(RuntimeError):
    """Indica que el proveedor gratuito agotó su cuota."""


_MENSAJE_LIMITE = "El servicio de IA gratuito llegó a su límite; intenta más tarde"
_INDICADORES_LIMITE = ("Free usage limit reached", "AI_RetryError", "rate limit")


def extraer_json(texto: str) -> str:
    """Extrae el primer objeto JSON de una respuesta, incluso si trae cercas."""
    limpio = re.sub(r"```(?:json)?", "", texto).replace("```", "").strip()
    inicio = limpio.find("{")
    if inicio < 0:
        raise ValueError("No se encontró un objeto JSON")
    valor, _ = json.JSONDecoder().raw_decode(limpio[inicio:])
    return json.dumps(valor, ensure_ascii=False)


def _opencode(prompt: str) -> str:
    """Ejecuta opencode y detecta límites mientras lee stderr."""
    with tempfile.TemporaryDirectory() as directorio:
        proc = subprocess.Popen(
            [
                "opencode",
                "run",
                "-m",
                os.getenv("OPENCODE_MODEL", "opencode/big-pickle"),
                "--format",
                "json",
                "--print-logs",
                "--log-level",
                "WARN",
                prompt,
            ],
            cwd=directorio,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            bufsize=1,
        )
        stdout = []
        stderr = []
        limite = threading.Event()

        def leer_stdout():
            stdout.append(proc.stdout.read())

        def leer_stderr():
            for linea in proc.stderr:
                stderr.append(linea)
                if any(
                    indicador.casefold() in linea.casefold() for indicador in _INDICADORES_LIMITE
                ):
                    limite.set()
                    proc.kill()
                    return

        lector_salida = threading.Thread(target=leer_stdout, daemon=True)
        lector_error = threading.Thread(target=leer_stderr, daemon=True)
        lector_salida.start()
        lector_error.start()
        try:
            proc.wait(timeout=int(os.getenv("OPENCODE_TIMEOUT_S", "90")))
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait()
            raise
        finally:
            lector_salida.join(timeout=1)
            lector_error.join(timeout=1)
        if limite.is_set():
            raise LimiteLLM(_MENSAJE_LIMITE)

    textos = []
    for linea in (stdout[0] if stdout else "").splitlines():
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
        raise RuntimeError("".join(stderr) or "opencode falló")
    return "".join(textos)


def _openai_compat(prompt: str) -> str:
    """Llama un endpoint compatible con OpenAI sin exponer la llave de acceso."""
    base_url = os.environ["LLM_BASE_URL"].rstrip("/")
    llave = os.environ["LLM_API_KEY"]
    respuesta = httpx.post(
        f"{base_url}/chat/completions",
        headers={"Authorization": f"Bearer {llave}"},
        json={
            "model": os.getenv("LLM_MODEL", ""),
            "messages": [
                {"role": "user", "content": prompt},
            ],
            "response_format": {"type": "json_object"},
            "temperature": 0,
        },
        # Gemini a veces tarda; mejor cortar y reintentar que esperar un minuto.
        timeout=float(os.getenv("LLM_TIMEOUT_S", "60")),
    )
    if respuesta.status_code == 429:
        raise LimiteLLM(_MENSAJE_LIMITE)
    respuesta.raise_for_status()
    return respuesta.json()["choices"][0]["message"]["content"]


def _claude_cli(system: str, usuario: str, modelo_salida: type[BaseModel]) -> str:
    """Llama Claude CLI con el esquema de salida solicitado."""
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


def _prompt_opencode(system: str, usuario: str, modelo_salida: type[BaseModel]) -> str:
    """Incluye el esquema JSON en el prompt de opencode."""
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


def _llamar_backend(
    backend: str, system: str, usuario: str, modelo_salida: type[BaseModel], prompt: str
) -> str:
    """Invoca el backend indicado."""
    if backend == "opencode":
        return _opencode(prompt)
    if backend == "claude_cli":
        return _claude_cli(system, usuario, modelo_salida)
    if backend == "openai_compat":
        return _openai_compat(prompt)
    raise ValueError(f"LLM_BACKEND no reconocido: {backend}")


def llamar_estructurado(system: str, usuario: str, modelo_salida: type[BaseModel]) -> BaseModel:
    """Prueba proveedores en orden y reintenta una respuesta que no valida el esquema."""
    motores = [motor.strip() for motor in os.getenv("LLM_BACKEND", "opencode").split(",")]
    permitidos = {"opencode", "claude_cli", "openai_compat"}
    if not motores or any(motor not in permitidos for motor in motores):
        raise ValueError("LLM_BACKEND contiene un proveedor no reconocido")
    prompt = _prompt_opencode(system, usuario, modelo_salida)
    for intento in range(2):
        for indice, motor in enumerate(motores):
            try:
                texto = _llamar_backend(motor, system, usuario, modelo_salida, prompt)
                break
            except (
                LimiteLLM,
                httpx.TimeoutException,
                httpx.NetworkError,
                httpx.HTTPStatusError,
                subprocess.TimeoutExpired,
            ) as error:
                if indice == len(motores) - 1:
                    raise error
        try:
            return modelo_salida.model_validate_json(extraer_json(texto))
        except (ValueError, json.JSONDecodeError) as error:
            # pydantic.ValidationError hereda de ValueError.
            if intento:
                raise
            prompt += (
                "\n\nTu respuesta anterior NO cumplió el esquema. Errores:\n"
                f"{str(error)[:1500]}\nCorrige y responde SOLO con JSON válido."
            )
    raise AssertionError("inalcanzable")

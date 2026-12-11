import json

import pytest
from pydantic import BaseModel

from app.llm import LimiteLLM, extraer_json, llamar_estructurado


def test_extraer_json():
    assert json.loads(extraer_json('```json\n{"a":1}\n```')) == {"a": 1}


def test_error_opencode(monkeypatch):
    class M(BaseModel):
        a: int

    monkeypatch.setenv("LLM_BACKEND", "opencode")

    def error(_prompt):
        raise RuntimeError("boom")

    monkeypatch.setattr("app.llm._opencode", error)
    with pytest.raises(RuntimeError, match="boom"):
        llamar_estructurado("s", "u", M)


def test_opencode_detecta_limite_en_stderr(monkeypatch):
    import time

    class Proc:
        returncode = -9

        def __init__(self, *args, **kwargs):
            import io

            self.stdout = io.StringIO("")
            self.stderr = io.StringIO("Free usage limit reached\n")

        def wait(self, timeout=None):
            return -9

        def kill(self):
            pass

    monkeypatch.setattr("app.llm.subprocess.Popen", Proc)
    inicio = time.monotonic()
    with pytest.raises(LimiteLLM, match="El servicio de IA gratuito llegó a su límite"):
        from app.llm import _opencode

        _opencode("prompt")
    assert time.monotonic() - inicio < 2


def test_fallback_de_429_a_opencode(monkeypatch):
    import httpx

    class M(BaseModel):
        a: int

    monkeypatch.setenv("LLM_BACKEND", "openai_compat,opencode")
    monkeypatch.setenv("LLM_BASE_URL", "https://api.example.test/v1")
    monkeypatch.setenv("LLM_API_KEY", "secreto-falso")
    monkeypatch.setenv("LLM_MODEL", "modelo")

    def post(*args, **kwargs):
        return httpx.Response(429, request=httpx.Request("POST", args[0]))

    monkeypatch.setattr("app.llm.httpx.post", post)
    monkeypatch.setattr("app.llm._opencode", lambda prompt: '{"a":1}')
    assert llamar_estructurado("s", "u", M).a == 1

import json

import pytest
from pydantic import BaseModel

from app.llm import extraer_json, llamar_estructurado


def test_extraer_json():
    assert json.loads(extraer_json('```json\n{"a":1}\n```')) == {"a": 1}


def test_error_opencode(monkeypatch):
    class M(BaseModel):
        a: int

    class Proc:
        stdout = json.dumps({"type": "error", "error": {"data": {"message": "boom"}}}) + "\n"
        stderr = ""
        returncode = 0

    monkeypatch.setenv("LLM_BACKEND", "opencode")
    monkeypatch.setattr("app.llm.subprocess.run", lambda *a, **k: Proc())
    with pytest.raises(RuntimeError, match="boom"):
        llamar_estructurado("s", "u", M)

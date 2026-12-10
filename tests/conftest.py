import pytest


@pytest.fixture(autouse=True)
def _modo_demo(monkeypatch):
    """Por defecto las pruebas corren sin red ni IA; las de nodos reales ponen MODO_DEMO=0."""
    monkeypatch.setenv("MODO_DEMO", "1")

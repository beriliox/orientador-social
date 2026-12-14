import pytest

from src import config


@pytest.fixture(autouse=True)
def registro_temporal(tmp_path, monkeypatch):
    """Las pruebas no escriben en logs/."""
    monkeypatch.setattr(config, "CARPETA_LOGS", tmp_path / "logs")
    return tmp_path / "logs"

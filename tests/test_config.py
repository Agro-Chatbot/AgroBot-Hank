import importlib

from chatbot import config


def test_rutas_vacias_en_env_usan_el_default(monkeypatch):
    monkeypatch.setenv("CSV_PATH", "")
    monkeypatch.setenv("PRECIP_CSV_PATH", "")
    try:
        importlib.reload(config)
        assert config.CSV_PATH == config.PROJECT_ROOT / "data/sample.csv"
        assert config.PRECIP_CSV_PATH == config.PROJECT_ROOT / "data/Campo_precipitaciones_2018-2026.csv"
    finally:
        monkeypatch.undo()
        importlib.reload(config)

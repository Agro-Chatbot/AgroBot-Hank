import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pytest

from chatbot import config, service
from chatbot.charts import ChartError


@pytest.fixture(autouse=True)
def _output_tmp(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "OUTPUT_DIR", tmp_path)


@pytest.fixture
def ds():
    return service.Dataset({"tasas": []}, "schema", object())


def _patch(monkeypatch, fn):
    monkeypatch.setattr(service, "answer", fn)


def test_vacio(ds):
    r = service.ask("   ", ds, [])
    assert r.kind == "invalid"


def test_largo(ds):
    r = service.ask("x" * (service.MAX_QUERY_LEN + 1), ds, [])
    assert r.kind == "invalid"
    assert str(service.MAX_QUERY_LEN) in r.text


def test_chart(ds, monkeypatch, tmp_path):
    fig = plt.figure()
    _patch(monkeypatch, lambda *a, **k: (fig, "texto", {"name": "bar_chart"}))
    r = service.ask("hola", ds, [])
    assert r.kind == "chart" and r.image_png
    assert r.tool_call == {"name": "bar_chart"}
    assert (tmp_path / "ultimo_grafico.png").exists()
    assert not plt.fignum_exists(fig.number)


def test_texto_y_historial(ds, monkeypatch):
    seen = {}

    def fake(query, df, schema, history=None, warehouse=None):
        seen["history"] = history
        return None, "solo texto", "SELECT 1"

    _patch(monkeypatch, fake)
    hist = [{"query": "q", "text": "t", "tool_call": None, "img_bytes": None}]
    r = service.ask("hola", ds, hist)
    assert (r.kind, r.text, r.tool_call) == ("text", "solo texto", "SELECT 1")
    assert seen["history"] is hist


def test_chart_error(ds, monkeypatch):
    def boom(*a, **k):
        raise ChartError("x")

    _patch(monkeypatch, boom)
    r = service.ask("hola", ds, [])
    assert r.kind == "error" and "gráfico" in r.text


def test_excepcion_generica(ds, monkeypatch):
    def boom(*a, **k):
        raise ValueError("x")

    _patch(monkeypatch, boom)
    r = service.ask("hola", ds, [])
    assert r.kind == "error" and "inesperado" in r.text


def test_load_dataset_archivo_faltante(monkeypatch):
    def boom():
        raise FileNotFoundError("x")

    monkeypatch.setattr(service, "load_datasets", boom)
    with pytest.raises(service.DatasetError, match="No se pudo cargar"):
        service.load_dataset()

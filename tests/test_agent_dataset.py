"""answer_trace con un dict de datasets y una tool call sobre `precipitaciones`."""

from unittest.mock import MagicMock

import matplotlib
import pandas as pd

from chatbot.agent import answer_trace

matplotlib.use("Agg")


def _resp(blocks):
    r = MagicMock()
    r.content = blocks
    return r


def test_answer_trace_dataset_precipitaciones(monkeypatch):
    tool = MagicMock(type="tool_use", id="tu_1")
    tool.name = "bar_chart"
    tool.input = {"dataset": "precipitaciones", "x": "Anio", "y": "Precipitación mm", "agg": "sum"}
    texto = MagicMock(type="text", text="Llovió más en 2020.")
    client = MagicMock()
    client.messages.create.side_effect = [_resp([tool]), _resp([texto])]
    monkeypatch.setattr("chatbot.agent.get_client", lambda: client)

    dfs = {
        "tasas": pd.DataFrame({"Campo": ["A", "B"], "Tasa": [1.0, 2.0]}),
        "precipitaciones": pd.DataFrame(
            {"Anio": [2020, 2020, 2021], "Precipitación mm": [10.0, 20.0, 5.0]}
        ),
    }
    trace = answer_trace("¿Cuánto llovió por año?", dfs, "schema")

    assert trace["status"] == "ok"
    assert "30.0" in trace["summary"]  # suma 2020 de precipitaciones; tasas no tiene Anio
    assert trace["calls"][0]["input"]["dataset"] == "precipitaciones"

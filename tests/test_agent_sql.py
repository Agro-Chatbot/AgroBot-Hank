"""Tests de chatbot.agent con almacén SQL (`consultar_sql`) y cliente falso."""

import matplotlib
import matplotlib.pyplot as plt
import pandas as pd
import pytest
from unittest.mock import MagicMock, patch

from chatbot.agent import MAX_STEPS, answer, answer_trace
from chatbot.warehouse import Warehouse

matplotlib.use("Agg")


def _tu(name, inp, tid="tu"):
    b = MagicMock()
    b.type, b.id, b.name, b.input = "tool_use", tid, name, inp
    return b


def _tx(text):
    b = MagicMock()
    b.type, b.text = "text", text
    return b


def _resp(*blocks):
    r = MagicMock()
    r.content = list(blocks)
    return r


def _sql(sql, tid="tu"):
    return _resp(_tu("consultar_sql", {"sql": sql}, tid))


@pytest.fixture
def wh():
    df = pd.DataFrame({"cat": ["A", "B", "A"], "val": [1.0, 2.0, 3.0]})
    return Warehouse({"tasas": df})


@pytest.fixture
def df():
    return pd.DataFrame({"cat": ["A", "B"], "val": [10.0, 20.0]})


def _run(responses, df, wh, **kw):
    with patch("chatbot.agent.get_client") as gc:
        client = gc.return_value
        client.messages.create.side_effect = responses
        out = answer("q", df, "schema", warehouse=wh, **kw)
    return out, client


def test_sql_then_text(df, wh):
    (fig, text, call), client = _run(
        [_sql("SELECT cat, SUM(val) AS t FROM tasas GROUP BY cat"), _resp(_tx("Listo."))], df, wh
    )
    assert fig is None and text == "Listo."
    assert call["name"] == "consultar_sql"
    names = [t["name"] for t in client.messages.create.call_args_list[0].kwargs["tools"]]
    assert "consultar_sql" in names


def test_sql_then_chart_on_result(df, wh):
    chart = _tu("bar_chart", {"x": "cat", "y": "t", "agg": "sum", "filter_col": "zz", "dataset": "tasas"}, "t2")
    (fig, text, call), _ = _run(
        [
            _sql("SELECT cat, SUM(val) AS t FROM tasas GROUP BY cat"),
            _resp(chart),
            _resp(_tx("Explicación.")),
        ],
        df,
        wh,
    )
    assert fig is not None and text == "Explicación."
    assert call["name"] == "bar_chart"
    plt.close(fig)


def test_chart_without_sql_uses_datasets(df, wh):
    chart = _tu("bar_chart", {"x": "cat", "y": "val", "agg": "sum"})
    (fig, text, call), _ = _run([_resp(chart), _resp(_tx("Ok."))], df, wh)
    assert fig is not None and call["name"] == "bar_chart"
    plt.close(fig)


def test_sql_error_then_correction(df, wh):
    (fig, text, _), client = _run(
        [_sql("SELECT * FROM nada"), _sql("SELECT cat FROM tasas"), _resp(_tx("Corregido."))], df, wh
    )
    assert text == "Corregido."
    msgs = client.messages.create.call_args_list[1].kwargs["messages"]  # lista compartida
    results = [m["content"][0] for m in msgs if isinstance(m["content"], list) and "tool_use_id" in m["content"][0]]
    assert results[0]["is_error"] is True and "is_error" not in results[1]


def test_sum_tasa_barrier(df, wh):
    bad = _sql('SELECT SUM("Kg MS ha/día") FROM tasas')
    (_, text, _), client = _run([bad, _resp(_tx("Ok."))], df, wh)
    result = client.messages.create.call_args_list[1].kwargs["messages"][-1]["content"][0]
    assert result["is_error"] and "No sumes la tasa" in result["content"]


def test_last_step_forces_text(df, wh):
    responses = [_sql("SELECT cat FROM tasas", f"t{i}") for i in range(MAX_STEPS - 1)]
    responses.append(_resp(_tx("Parcial.")))
    (_, text, _), client = _run(responses, df, wh)
    assert text == "Parcial."
    last = client.messages.create.call_args_list[-1].kwargs
    assert last["tool_choice"] == {"type": "none"}
    assert "ÚLTIMO PASO" in last["system"]


def test_history_still_sent(df, wh):
    hist = [{"query": "antes", "text": "resp", "tool_call": None}]
    _, client = _run([_resp(_tx("Hola."))], df, wh, history=hist)
    msgs = client.messages.create.call_args.kwargs["messages"]
    assert msgs[0] == {"role": "user", "content": "antes"}
    assert msgs[-1]["content"] == "q"


def test_explain_declares_tools_in_sql_path(df, wh):
    chart = _tu("bar_chart", {"x": "cat", "y": "t", "agg": "sum"}, "t2")
    (fig, _, _), client = _run(
        [_sql("SELECT cat, SUM(val) AS t FROM tasas GROUP BY cat"), _resp(chart), _resp(_tx("E."))],
        df,
        wh,
    )
    kw = client.messages.create.call_args_list[-1].kwargs
    assert kw["tool_choice"] == {"type": "none"} and kw["tools"]
    plt.close(fig)


def test_answer_trace_records_sql_calls(df, wh):
    with patch("chatbot.agent.get_client") as gc:
        gc.return_value.messages.create.side_effect = [
            _sql("SELECT * FROM nada"),
            _sql("SELECT cat FROM tasas"),
            _resp(_tx("Fin.")),
        ]
        res = answer_trace("q", df, "schema", warehouse=wh)
    assert [c["name"] for c in res["calls"]] == ["consultar_sql", "consultar_sql"]
    assert "error" in res["calls"][0] and "error" not in res["calls"][1]
    assert res["explanation"] == "Fin."

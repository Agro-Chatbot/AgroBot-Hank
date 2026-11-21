"""Tests del adaptador a APIs compatibles con OpenAI y de la selección de proveedor."""

import json
import sys
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

from chatbot import config, llm
from chatbot.charts import tool_schemas
from chatbot.llm_openai import (
    OpenAICompatClient,
    convert_messages,
    convert_response,
    convert_tools,
)
from chatbot.agent import CONSULTAR_SQL_SCHEMA


def _call(id_, name, args):
    return SimpleNamespace(id=id_, function=SimpleNamespace(name=name, arguments=args))


def _resp(content=None, tool_calls=None, finish="stop", usage=(7, 3)):
    return SimpleNamespace(
        choices=[
            SimpleNamespace(
                message=SimpleNamespace(content=content, tool_calls=tool_calls),
                finish_reason=finish,
            )
        ],
        usage=SimpleNamespace(prompt_tokens=usage[0], completion_tokens=usage[1]),
    )


# --- tools -----------------------------------------------------------------

def test_convert_tools_formato_openai():
    (t,) = convert_tools([{"name": "f", "description": "d", "input_schema": {"type": "object"}}])
    assert t == {
        "type": "function",
        "function": {"name": "f", "description": "d", "parameters": {"type": "object"}},
    }


def test_oneof_se_normaliza_a_anyof_en_todas_las_tools():
    # el schema completo de las tools (con filtros) usa oneOf; el adaptador lo convierte
    assert "oneOf" in json.dumps(tool_schemas())
    converted = json.dumps(convert_tools(tool_schemas()))
    assert "oneOf" not in converted
    assert "anyOf" in converted


def test_convert_tools_cubre_todas_las_tools_sql():
    assert len(convert_tools([*tool_schemas(), CONSULTAR_SQL_SCHEMA])) == len(tool_schemas()) + 1


# --- mensajes --------------------------------------------------------------

def _anthropic_style_history():
    tool_use = SimpleNamespace(type="tool_use", id="c1", name="consultar_sql", input={"sql": "select 1"})
    return [
        {"role": "user", "content": "pregunta"},
        {"role": "assistant", "content": [SimpleNamespace(type="text", text="miro"), tool_use]},
        {
            "role": "user",
            "content": [
                {"type": "tool_result", "tool_use_id": "c1", "content": "Resultado...", "is_error": True}
            ],
        },
    ]


def test_convert_messages_historial_con_tool_use_y_tool_result():
    out = convert_messages("SYS", _anthropic_style_history())
    assert out[0] == {"role": "system", "content": "SYS"}
    assert out[1] == {"role": "user", "content": "pregunta"}
    assistant = out[2]
    assert assistant["content"] == "miro"
    assert assistant["tool_calls"] == [
        {
            "id": "c1",
            "type": "function",
            "function": {"name": "consultar_sql", "arguments": '{"sql": "select 1"}'},
        }
    ]
    assert out[3] == {"role": "tool", "tool_call_id": "c1", "content": "ERROR: Resultado..."}


def test_convert_messages_assistant_solo_tool_use_tiene_content_none():
    msgs = [
        {"role": "assistant", "content": [SimpleNamespace(type="tool_use", id="x", name="f", input={})]}
    ]
    assert convert_messages(None, msgs)[0]["content"] is None


# --- respuesta -------------------------------------------------------------

def test_convert_response_texto():
    r = convert_response(_resp(content="hola"))
    assert [b.type for b in r.content] == ["text"] and r.content[0].text == "hola"
    assert (r.usage.input_tokens, r.usage.output_tokens, r.stop_reason) == (7, 3, "end_turn")


def test_convert_response_solo_la_primera_tool_call():
    r = convert_response(
        _resp(tool_calls=[_call("a", "f", '{"x": 1}'), _call("b", "g", "{}")], finish="tool_calls")
    )
    (block,) = r.content
    assert (block.type, block.id, block.name, block.input) == ("tool_use", "a", "f", {"x": 1})
    assert r.stop_reason == "tool_use"


@pytest.mark.parametrize("args", ["{no es json", "", None, "[1, 2]"])
def test_convert_response_argumentos_invalidos_dan_dict_vacio(args):
    r = convert_response(_resp(tool_calls=[_call("a", "f", args)], finish="tool_calls"))
    assert r.content[0].input == {}


def test_convert_response_sin_id_genera_uno():
    r = convert_response(_resp(tool_calls=[_call("", "f", "{}")]))
    assert r.content[0].id.startswith("call_")


# --- cliente ---------------------------------------------------------------

def test_cliente_traduce_pedido_y_respuesta():
    fake = MagicMock()
    fake.chat.completions.create.return_value = _resp(content="ok")
    client = OpenAICompatClient(client=fake)

    resp = client.messages.create(
        model="m",
        max_tokens=50,
        system="SYS",
        tools=[*tool_schemas(), CONSULTAR_SQL_SCHEMA],
        tool_choice={"type": "auto", "disable_parallel_tool_use": True},
        messages=_anthropic_style_history(),
    )

    sent = fake.chat.completions.create.call_args.kwargs
    assert sent["model"] == "m" and sent["max_tokens"] == 50
    assert sent["tool_choice"] == "auto" and "consultar_sql" in [t["function"]["name"] for t in sent["tools"]]
    assert sent["messages"][0]["role"] == "system"
    assert resp.content[0].text == "ok"


def test_cliente_sin_tools_no_las_envia():
    fake = MagicMock()
    fake.chat.completions.create.return_value = _resp(content="ok")
    OpenAICompatClient(client=fake).messages.create(
        model="m", max_tokens=5, messages=[{"role": "user", "content": "x"}]
    )
    sent = fake.chat.completions.create.call_args.kwargs
    assert "tools" not in sent and "tool_choice" not in sent


# --- selección de proveedor ------------------------------------------------

@pytest.fixture
def fresh_client(monkeypatch):
    monkeypatch.setattr(llm, "_client", None)


def test_get_client_proveedor_desconocido(monkeypatch, fresh_client):
    monkeypatch.setattr(config, "LLM_PROVIDER", "nadie")
    with pytest.raises(RuntimeError, match="desconocido"):
        llm.get_client()


def test_get_client_sin_api_key(monkeypatch, fresh_client):
    monkeypatch.setattr(config, "LLM_PROVIDER", "gemini")
    monkeypatch.setattr(config, "LLM_MODEL", "m")
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    with pytest.raises(RuntimeError, match="GEMINI_API_KEY"):
        llm.get_client()


def test_get_client_gemini_usa_adaptador(monkeypatch, fresh_client):
    monkeypatch.setattr(config, "LLM_PROVIDER", "gemini")
    monkeypatch.setattr(config, "LLM_MODEL", "m")
    monkeypatch.setenv("GEMINI_API_KEY", "k")
    # sin el paquete `openai` real: módulo falso con la clase que usa el adaptador
    monkeypatch.setitem(sys.modules, "openai", SimpleNamespace(OpenAI=MagicMock()))
    assert isinstance(llm.get_client(), OpenAICompatClient)


def test_get_client_anthropic(monkeypatch, fresh_client):
    monkeypatch.setattr(config, "LLM_PROVIDER", "anthropic")
    monkeypatch.setattr(config, "LLM_MODEL", "m")
    monkeypatch.setattr(config, "ANTHROPIC_API_KEY", "k")
    assert type(llm.get_client()).__module__.startswith("anthropic")


def test_openai_compat_exige_base_url(monkeypatch, fresh_client):
    monkeypatch.setattr(config, "LLM_PROVIDER", "openai_compat")
    monkeypatch.setattr(config, "LLM_MODEL", "m")
    monkeypatch.setitem(config.PROVIDERS["openai_compat"], "base_url", None)
    with pytest.raises(RuntimeError, match="LLM_BASE_URL"):
        llm.get_client()


# --- el agente SQL completo sobre el adaptador -----------------------------

def test_agente_sql_completo_sobre_el_adaptador(monkeypatch):
    import pandas as pd

    from chatbot import agent
    from chatbot.warehouse import Warehouse

    tasas = pd.DataFrame(
        {
            "Fecha": ["2025-01-05", "2025-02-05"],
            "Campo": ["A", "B"],
            "Lote": ["1", "2"],
            "Recurso": ["Campo natural"] * 2,
            "Kg MS ha/día": [10.0, 30.0],
            "Superficie ha": [5.0, 8.0],
        }
    )
    wh = Warehouse.from_datasets({"tasas": tasas})

    fake = MagicMock()
    fake.chat.completions.create.side_effect = [
        _resp(
            tool_calls=[_call("c1", "consultar_sql",
                              '{"sql": "select Campo, avg(\\"Kg MS ha/día\\") m from tasas group by 1"}')],
            finish="tool_calls",
        ),
        _resp(
            tool_calls=[_call("c2", "bar_chart", '{"x": "Campo", "y": "m", "agg": "mean"}')],
            finish="tool_calls",
        ),
        _resp(content="B crece más que A."),
    ]
    monkeypatch.setattr(agent, "get_client", lambda: OpenAICompatClient(client=fake))

    fig, text, tool_call = agent.answer("compará campos", tasas, "schema", warehouse=wh)

    assert fig is not None and text == "B crece más que A."
    calls = fake.chat.completions.create.call_args_list
    assert len(calls) == 3
    roles = [m["role"] for m in calls[2].kwargs["messages"]]
    assert roles == ["system", "user", "assistant", "tool", "assistant", "tool"]
    assert "tools" in calls[2].kwargs


def test_thought_signature_de_gemini_viaja_de_ida_y_vuelta():
    """Gemini 3 exige reenviar `extra_content` (thought_signature) de cada tool call."""
    extra = {"google": {"thought_signature": "abc"}}
    call = SimpleNamespace(
        id="c1",
        function=SimpleNamespace(name="consultar_sql", arguments='{"sql": "select 1"}'),
        extra_content=extra,
    )
    resp = convert_response(_resp(tool_calls=[call], finish="tool_calls"))
    assert resp.content[0].extra_content == extra

    history = [
        {"role": "user", "content": "q"},
        {"role": "assistant", "content": resp.content},
        {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "c1", "content": "r"}]},
    ]
    sent = convert_messages(None, history)
    assert sent[1]["tool_calls"][0]["extra_content"] == extra


def test_tool_call_sin_extra_content_no_lo_envia():
    resp = convert_response(_resp(tool_calls=[_call("c1", "f", "{}")]))
    sent = convert_messages(
        None, [{"role": "assistant", "content": resp.content}]
    )
    assert "extra_content" not in sent[0]["tool_calls"][0]


def test_tool_choice_none_se_traduce():
    fake = MagicMock()
    fake.chat.completions.create.return_value = _resp(content="ok")
    OpenAICompatClient(client=fake).messages.create(
        model="m", max_tokens=5, messages=[{"role": "user", "content": "x"}],
        tools=[*tool_schemas(), CONSULTAR_SQL_SCHEMA], tool_choice={"type": "none"},
    )
    assert fake.chat.completions.create.call_args.kwargs["tool_choice"] == "none"

"""Adaptador a APIs compatibles con OpenAI (Gemini, Groq, OpenRouter, ...).

El resto del proyecto habla el formato de Anthropic (`client.messages.create`, bloques
`text`/`tool_use`/`tool_result`, `tools` con `input_schema`). Este módulo expone esa misma
interfaz mínima sobre `chat.completions` de OpenAI, traduciendo pedidos y respuestas, para que
`agent.py` funcione sin cambios con otro proveedor.

Limitación deliberada: de cada respuesta se conserva SOLO la primera tool call (el agente usa
una tool por turno); así el historial que se reenvía siempre tiene cada tool call respondida.
"""

import json
import uuid
from types import SimpleNamespace
from typing import Any

_STOP_REASONS = {"stop": "end_turn", "tool_calls": "tool_use", "length": "max_tokens"}


def _get(obj: Any, key: str, default=None):
    return obj.get(key, default) if isinstance(obj, dict) else getattr(obj, key, default)


def _sanitize_schema(node):
    """Normaliza un JSON Schema para proveedores estrictos: `oneOf` -> `anyOf`."""
    if isinstance(node, dict):
        return {
            ("anyOf" if k == "oneOf" else k): _sanitize_schema(v) for k, v in node.items()
        }
    if isinstance(node, list):
        return [_sanitize_schema(v) for v in node]
    return node


def convert_tools(tools: list[dict]) -> list[dict]:
    return [
        {
            "type": "function",
            "function": {
                "name": t["name"],
                "description": t.get("description", ""),
                "parameters": _sanitize_schema(
                    t.get("input_schema", {"type": "object", "properties": {}})
                ),
            },
        }
        for t in tools
    ]


def _tool_call_dict(block) -> dict:
    call = {
        "id": _get(block, "id"),
        "type": "function",
        "function": {
            "name": _get(block, "name"),
            "arguments": json.dumps(_get(block, "input") or {}),
        },
    }
    # Gemini 3 exige reenviar la `thought_signature` (viaja en `extra_content`) de cada tool
    # call en el turno siguiente; sin ella responde 400.
    extra = _get(block, "extra_content")
    if extra:
        call["extra_content"] = extra
    return call


def convert_messages(system: str | None, messages: list[dict]) -> list[dict]:
    out: list[dict] = [{"role": "system", "content": system}] if system else []
    for m in messages:
        role, content = m["role"], m["content"]
        if isinstance(content, str):
            out.append({"role": role, "content": content})
            continue

        if role == "assistant":
            texts = [_get(b, "text") for b in content if _get(b, "type") == "text"]
            calls = [_tool_call_dict(b) for b in content if _get(b, "type") == "tool_use"]
            msg: dict = {"role": "assistant", "content": "".join(texts) or None}
            if calls:
                msg["tool_calls"] = calls
            out.append(msg)
        else:  # user: tool_result(s) y/o texto
            for b in content:
                if _get(b, "type") == "tool_result":
                    out.append(
                        {
                            "role": "tool",
                            "tool_call_id": _get(b, "tool_use_id"),
                            "content": ("ERROR: " if _get(b, "is_error") else "")
                            + str(_get(b, "content", "")),
                        }
                    )
                elif _get(b, "type") == "text":
                    out.append({"role": "user", "content": _get(b, "text")})
    return out


def _parse_arguments(raw: str | None) -> dict:
    try:
        value = json.loads(raw or "{}")
    except json.JSONDecodeError:
        return {}
    return value if isinstance(value, dict) else {}


def convert_response(resp) -> SimpleNamespace:
    choice = resp.choices[0]
    message = choice.message
    content = []
    if message.content:
        content.append(SimpleNamespace(type="text", text=message.content))
    if message.tool_calls:
        call = message.tool_calls[0]  # solo la primera: ver docstring del módulo
        content.append(
            SimpleNamespace(
                type="tool_use",
                id=call.id or f"call_{uuid.uuid4().hex[:12]}",
                name=call.function.name,
                input=_parse_arguments(call.function.arguments),
                extra_content=getattr(call, "extra_content", None),
            )
        )
    usage = getattr(resp, "usage", None)
    return SimpleNamespace(
        content=content,
        stop_reason=_STOP_REASONS.get(choice.finish_reason, choice.finish_reason),
        usage=SimpleNamespace(
            input_tokens=getattr(usage, "prompt_tokens", None),
            output_tokens=getattr(usage, "completion_tokens", None),
        ),
    )


class OpenAICompatClient:
    """Cliente con la forma `client.messages.create(...)` de Anthropic."""

    def __init__(self, api_key: str = "", base_url: str | None = None, client=None):
        if client is None:
            from openai import OpenAI

            # max_retries: los planes gratuitos devuelven 429 seguido; el SDK reintenta.
            # timeout: el plan gratuito a veces encola o demora minutos; mejor fallar que colgar.
            client = OpenAI(api_key=api_key, base_url=base_url, max_retries=2, timeout=90.0)
        self._client = client
        self.messages = SimpleNamespace(create=self._create)

    def _create(self, *, model, max_tokens, messages, system=None, tools=None,
                tool_choice=None, **_ignored):
        params: dict = {
            "model": model,
            "max_tokens": max_tokens,
            "messages": convert_messages(system, messages),
        }
        if tools:
            params["tools"] = convert_tools(tools)
            none = _get(tool_choice, "type") == "none"
            params["tool_choice"] = "none" if none else "auto"
        return convert_response(self._client.chat.completions.create(**params))

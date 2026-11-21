"""Orquestación: consulta NL -> Claude elige tool -> gráfico -> explicación."""

import json
import re

import matplotlib.pyplot as plt

from . import config, prompt
from .charts import ChartError, run_tool, tool_schemas
from .llm import get_client
from .warehouse import SqlError

MAX_TOKENS = 1024
MAX_RETRIES = 1  # reintentos si Claude pasa params inválidos
MAX_HISTORY_TURNS = 5  # turnos previos que se mandan como contexto
MAX_STEPS = 8  # llamadas al modelo por pregunta en modo SQL (consultas + correcciones + gráfico)
MAX_ROWS_SHOWN = 60  # filas del resultado SQL que se le muestran al modelo

CONSULTAR_SQL = "consultar_sql"
CONSULTAR_SQL_SCHEMA = {
    "name": CONSULTAR_SQL,
    "description": (
        "Ejecuta una consulta SQL de solo lectura (DuckDB) sobre las tablas del esquema y "
        "devuelve el resultado. Un único SELECT (o WITH ... SELECT) por llamada. Agregá y "
        "filtrá en SQL. Las tools de gráfico llamadas después grafican el resultado de la "
        "última consulta."
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            "sql": {"type": "string", "description": "Una sentencia SELECT de DuckDB."}
        },
        "required": ["sql"],
    },
}

# Parámetros de filtrado que no aplican al graficar el resultado de un SQL (ya se filtró en la consulta).
_FILTER_PARAMS = ("filter_col", "filter_val", "filters", "date_from", "date_to", "dataset")

_LAST_STEP_NOTICE = (
    "\n\nÚLTIMO PASO: ya no podés hacer más consultas ni gráficos. Respondé ahora, en texto, "
    "con lo que obtuviste hasta acá. Si no alcanza para responder del todo, decí claramente "
    "qué pudiste verificar y qué no, sin inventar."
)

# Barrera de dominio: `Kg MS ha/día` es una tasa; sumarla entre filas/fechas da cifras absurdas.
_SUM_TASA = re.compile(r'SUM\(\s*"Kg MS ha/día"\s*(\)|\*\s*\d|/)', re.IGNORECASE)
_SUM_TASA_ERROR = (
    "No sumes la tasa \"Kg MS ha/día\" entre filas o fechas (cuenta cada medición y cada lote). "
    "Usá AVG(\"Kg MS ha/día\") —o la media ponderada SUM(tasa * sup) / SUM(sup)— y multiplicá "
    "esa MEDIA por los días del período para obtener kg MS/ha; luego dividí por 8 para raciones/ha."
)


def _system_prompt(schema: str, sql: bool = False) -> str:
    return prompt.system_prompt(schema, sql=True) if sql else prompt.system_prompt(schema)


def _history_messages(history) -> list[dict]:
    """Convierte los últimos turnos del historial en mensajes user/assistant de texto plano."""
    messages = []
    for item in (history or [])[-MAX_HISTORY_TURNS:]:
        query, text = item.get("query"), item.get("text")
        if not query or not text:
            continue
        call = item.get("tool_call")
        if call:
            params = ", ".join(
                f"{k}={v if isinstance(v, str) else json.dumps(v, ensure_ascii=False)}"
                for k, v in call["input"].items()
            )
            etiqueta = "Consulta SQL" if call["name"] == CONSULTAR_SQL else "Gráfico generado"
            text += f"\n\n[{etiqueta}: {call['name']} · {params}]"
        messages.append({"role": "user", "content": query})
        messages.append({"role": "assistant", "content": text})
    return messages


def answer(query: str, df, schema: str, history=None, warehouse=None):
    """Devuelve (fig, texto, tool_call). `fig` y `tool_call` son `None` si Claude responde
    sin elegir una tool (p.ej. pide una aclaración o indica que el dato no existe).
    `tool_call` es {"name", "input"} de la llamada exitosa. `history` son los turnos previos
    ({"query", "text", "tool_call"}); se usan los últimos `MAX_HISTORY_TURNS`. Lanza
    `RuntimeError` solo ante fallos reales (ni tool ni texto, o reintentos de `ChartError`
    agotados). Con `warehouse` el modelo también puede usar `consultar_sql` (loop de hasta
    `MAX_STEPS` pasos); una respuesta solo texto devuelve como `tool_call` el último SQL.
    """
    client = get_client()
    messages = _history_messages(history) + [{"role": "user", "content": query}]
    if warehouse is not None:
        system = _system_prompt(schema, sql=True)
        res = _sql_loop(client, system, messages, df, warehouse, [], strict=True)
        return res["fig"], res["explanation"], res["tool_call"]
    system = _system_prompt(schema)

    for attempt in range(MAX_RETRIES + 1):
        resp = client.messages.create(
            model=config.LLM_MODEL,
            max_tokens=MAX_TOKENS,
            system=system,
            tools=tool_schemas(),
            tool_choice={"type": "auto", "disable_parallel_tool_use": True},
            messages=messages,
        )

        tool_use = next((b for b in resp.content if b.type == "tool_use"), None)
        if tool_use is None:
            # Claude respondió sin elegir tool (caso distinto de params inválidos).
            text = "".join(b.text for b in resp.content if b.type == "text").strip()
            if text:
                return None, text, None
            raise RuntimeError(
                "Claude no eligió ninguna tool y tampoco devolvió texto."
            )

        try:
            fig, summary = run_tool(tool_use.name, df, dict(tool_use.input))
        except ChartError as e:
            # Devolver el error a Claude para que corrija los parámetros
            messages.append({"role": "assistant", "content": resp.content})
            messages.append(
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "tool_result",
                            "tool_use_id": tool_use.id,
                            "content": f"Error: {e}",
                            "is_error": True,
                        }
                    ],
                }
            )
            continue

        try:
            explanation = _explain(client, system, messages, resp.content, tool_use, summary)
        except Exception:
            plt.close(fig)
            raise
        return fig, explanation, {"name": tool_use.name, "input": dict(tool_use.input)}

    raise RuntimeError("No se pudo generar un gráfico válido tras varios intentos.")


def answer_trace(query: str, df, schema: str, warehouse=None) -> dict:
    """Ejecuta el mismo loop agéntico que `answer` pero, en vez de devolver la figura,
    captura las tool calls que hace el agente (name + input, incluidos reintentos) y el
    texto de explicación. No renderiza ni guarda el gráfico.

    Devuelve {query, calls, summary, explanation, status} con
    status en {"ok", "no_tool", "failed"}. No lanza en los casos borde para no abortar un
    batch por una sola pregunta.
    """
    client = get_client()
    messages = [{"role": "user", "content": query}]
    calls: list[dict] = []
    if warehouse is not None:
        system = _system_prompt(schema, sql=True)
        res = _sql_loop(client, system, messages, df, warehouse, calls, strict=False)
        return {
            "query": query,
            "calls": calls,
            "summary": res["summary"],
            "explanation": res["explanation"],
            "status": res["status"],
        }
    system = _system_prompt(schema)

    # Forzamos una sola tool por turno (disable_parallel_tool_use): el diseño elige un
    # gráfico, y sin esto el agente a veces emite varios tool_use en paralelo y rompe el loop.
    for attempt in range(MAX_RETRIES + 1):
        resp = client.messages.create(
            model=config.LLM_MODEL,
            max_tokens=MAX_TOKENS,
            system=system,
            tools=tool_schemas(),
            tool_choice={"type": "auto", "disable_parallel_tool_use": True},
            messages=messages,
        )

        tool_use = next((b for b in resp.content if b.type == "tool_use"), None)
        if tool_use is None:
            text = "".join(b.text for b in resp.content if b.type == "text").strip()
            return {
                "query": query,
                "calls": calls,
                "summary": None,
                "explanation": text,
                "status": "no_tool",
            }

        call = {"name": tool_use.name, "input": dict(tool_use.input)}
        calls.append(call)

        try:
            fig, summary = run_tool(tool_use.name, df, dict(tool_use.input))
        except ChartError as e:
            call["error"] = str(e)
            messages.append({"role": "assistant", "content": resp.content})
            messages.append(
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "tool_result",
                            "tool_use_id": tool_use.id,
                            "content": f"Error: {e}",
                            "is_error": True,
                        }
                    ],
                }
            )
            continue

        # La tool call ya se resolvió (es lo que el doc quiere mostrar). Si el paso de
        # explicación falla —p. ej. el LLM no devuelve texto en esta corrida— igual
        # conservamos la llamada y los datos, con una nota en vez de abortar la pregunta.
        try:
            explanation = _explain(client, system, messages, resp.content, tool_use, summary)
            status = "ok"
        except Exception as e:  # noqa: BLE001
            explanation = f"_(El agente generó el gráfico; no devolvió texto explicativo: {e})_"
            status = "ok_sin_texto"
        finally:
            if fig is not None:
                plt.close(fig)
        return {
            "query": query,
            "calls": calls,
            "summary": summary,
            "explanation": explanation,
            "status": status,
        }

    return {
        "query": query,
        "calls": calls,
        "summary": None,
        "explanation": "",
        "status": "failed",
    }


def _explain(client, system, messages, assistant_content, tool_use, summary, tools=None):
    messages = messages + [
        {"role": "assistant", "content": assistant_content},
        {
            "role": "user",
            "content": [
                {
                    "type": "tool_result",
                    "tool_use_id": tool_use.id,
                    "content": (
                        f"Gráfico '{tool_use.name}' generado. Datos:\n{summary}\n\n"
                        "Explicá en 2-4 frases qué muestra el gráfico y el insight principal."
                    ),
                }
            ],
        },
    ]
    extra = {}
    if tools is not None:
        # El historial tiene tool_use de consultar_sql: la API exige declarar las tools.
        extra = {"tools": tools, "tool_choice": {"type": "none"}}
    resp = client.messages.create(
        model=config.LLM_MODEL,
        max_tokens=MAX_TOKENS,
        system=system,
        messages=messages,
        **extra,
    )
    text = "".join(b.text for b in resp.content if b.type == "text").strip()
    if not text:
        raise RuntimeError("Claude no devolvió texto en la explicación.")
    return text


def _format_result(df) -> str:
    shown = df.head(MAX_ROWS_SHOWN).copy()
    numeric = shown.select_dtypes("number").columns
    shown[numeric] = shown[numeric].round(4)
    texto = shown.to_csv(index=False)
    if len(df) > MAX_ROWS_SHOWN:
        texto += f"... (se muestran {MAX_ROWS_SHOWN} de {len(df)} filas)\n"
    return f"Resultado ({len(df)} filas, {len(df.columns)} columnas):\n{texto}"


def _tool_result_msg(tool_use, content: str, is_error: bool = False) -> dict:
    block = {"type": "tool_result", "tool_use_id": tool_use.id, "content": content}
    if is_error:
        block["is_error"] = True
    return {"role": "user", "content": [block]}


def _sql_loop(client, system, messages, df, warehouse, calls, strict):
    """Loop multi-paso con `consultar_sql` + tools de gráfico. Devuelve un dict con
    fig, explanation, tool_call, summary y status. Con `strict` lanza RuntimeError ante
    fallos reales (como `answer`); sin `strict` los reporta en `status` (como `answer_trace`).
    """
    tools = [CONSULTAR_SQL_SCHEMA, *tool_schemas()]
    resultado = None  # DataFrame de la última consulta exitosa
    last_sql = None  # tool_call del último SQL exitoso o no, para el historial

    def out(fig=None, explanation="", tool_call=None, summary=None, status="ok"):
        return {"fig": fig, "explanation": explanation, "tool_call": tool_call,
                "summary": summary, "status": status}

    for step in range(MAX_STEPS):
        last = step == MAX_STEPS - 1
        resp = client.messages.create(
            model=config.LLM_MODEL,
            max_tokens=MAX_TOKENS,
            system=system + _LAST_STEP_NOTICE if last else system,
            tools=tools,
            tool_choice=(
                {"type": "none"} if last else {"type": "auto", "disable_parallel_tool_use": True}
            ),
            messages=messages,
        )
        tool_use = next((b for b in resp.content if b.type == "tool_use"), None)
        if tool_use is None:
            text = "".join(b.text for b in resp.content if b.type == "text").strip()
            if text:
                return out(explanation=text, tool_call=last_sql, status="no_tool")
            if strict:
                raise RuntimeError("Claude no eligió ninguna tool y tampoco devolvió texto.")
            return out(status="no_tool")

        messages.append({"role": "assistant", "content": resp.content})
        params = dict(tool_use.input)

        if tool_use.name == CONSULTAR_SQL:
            sql = params.get("sql", "")
            call = {"name": CONSULTAR_SQL, "input": {"sql": sql}}
            calls.append(call)
            last_sql = {"name": CONSULTAR_SQL, "input": {"sql": sql}}
            try:
                if _SUM_TASA.search(sql):
                    raise SqlError(_SUM_TASA_ERROR)
                resultado = warehouse.query(sql)
            except SqlError as e:
                call["error"] = str(e)
                messages.append(_tool_result_msg(tool_use, f"Error: {e}", is_error=True))
            else:
                messages.append(_tool_result_msg(tool_use, _format_result(resultado)))
            continue

        call = {"name": tool_use.name, "input": params}
        calls.append(call)
        if resultado is None:
            data, run_params = df, params
        else:
            data = resultado
            run_params = {k: v for k, v in params.items() if k not in _FILTER_PARAMS}
        try:
            fig, summary = run_tool(tool_use.name, data, run_params)
        except ChartError as e:
            call["error"] = str(e)
            messages.append(_tool_result_msg(tool_use, f"Error: {e}", is_error=True))
            continue

        try:
            explanation = _explain(
                client, system, messages[:-1], resp.content, tool_use, summary, tools=tools
            )
            status = "ok"
        except Exception as e:  # noqa: BLE001
            if strict:
                plt.close(fig)
                raise
            explanation = f"_(El agente generó el gráfico; no devolvió texto explicativo: {e})_"
            status = "ok_sin_texto"
        if not strict:
            plt.close(fig)
            fig = None
        return out(fig, explanation, {"name": tool_use.name, "input": params}, summary, status)

    if strict:
        raise RuntimeError("No se pudo resolver la consulta.")
    return out(status="failed")

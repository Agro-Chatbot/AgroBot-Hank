# AgroBot-Hank

Chatbot de análisis de datos forrajeros/ganaderos orientado a un usuario rural no técnico.
Recibe consultas en lenguaje natural sobre datos de tasas de crecimiento de pasturas y
precipitaciones y responde con un **gráfico + un texto que lo explica**.

Casos de uso principales:

- Tasas de crecimiento de pasturas por lote/campaña/período.
- Soporte animal (cantidad de animales que soporta un lote o campaña en un período).
- Comparación entre campañas (rendimiento relativo de lotes o períodos).
- Impacto de sequía/clima en el crecimiento del recurso forrajero (cruce con lluvia).
- Demanda animal y raciones (cuánto pasto necesita un conjunto de animales).

## Cómo empezar

Con el entorno creado (ver [Setup](#setup)) y la clave del LLM en el `.env`:

```bash
streamlit run app.py
```

Se abre la app en http://localhost:8501, con los datasets de `data/` que apunta el
`.env.example` (ver [Datos](#datos)).

## Cómo funciona

Consulta en lenguaje natural → el LLM elige una **tool de graficado predefinida** con parámetros
validados vía *tool use* → pandas + Matplotlib generan el gráfico → el LLM explica los datos
agregados → Streamlit muestra gráfico + texto. Para cruces y agregados que las tools no cubren
(por ejemplo, lluvia contra tasa por período), el LLM puede consultar los datos con la tool
`consultar_sql`: una única sentencia `SELECT` sobre un DuckDB en memoria con las tablas `tasas` y
`precipitaciones`, sin acceso a archivos, con hasta 20.000 filas y 15 s de timeout, y hasta 8
pasos por pregunta para corregirse. Es el único código generado que se ejecuta; los gráficos
siempre salen de las tools predefinidas (`docs/decisiones/HANK-ADR-047`). El proveedor del LLM es
configurable (ver [Elegir el LLM](#elegir-el-llm)).

Este proyecto es el Trabajo Práctico Integrador de la materia IA Agéntica, Maestría en
Explotación de Datos (UBA).

## Setup

Requiere Python 3.11 (se recomienda instalarlo vía [pyenv](https://github.com/pyenv/pyenv),
no el Python del sistema ni un entorno conda).

```bash
# Instalar Python 3.11 con pyenv (si no está instalado)
pyenv install 3.11.13

# Crear el entorno virtual con el intérprete de pyenv
~/.pyenv/versions/3.11.13/bin/python3.11 -m venv .venv

# Activar e instalar dependencias (proveedores no-Anthropic + MLflow)
source .venv/bin/activate
pip install -r requirements.txt && pip install -e ".[proveedores,observabilidad]"

cp .env.example .env    # completar GEMINI_API_KEY (o la clave del proveedor elegido)
```

## Elegir el LLM

`LLM_PROVIDER` en el `.env` elige el proveedor, y la clave va en la variable que corresponde.
El `.env.example` viene con `gemini`.

| `LLM_PROVIDER` | Clave | Modelo por defecto | Notas |
|---|---|---|---|
| `anthropic` | `ANTHROPIC_API_KEY` | `claude-sonnet-4-6` | De pago, por token. |
| `gemini` | `GEMINI_API_KEY` | `gemini-3.5-flash-lite` | Plan gratuito en Google AI Studio. |
| `groq` | `GROQ_API_KEY` | `llama-3.3-70b-versatile` | Plan gratuito con límites por minuto y por día. |
| `openrouter` | `OPENROUTER_API_KEY` | `openrouter/free` | Modelos `:free` con tope diario. |
| `openai_compat` | `LLM_API_KEY` + `LLM_BASE_URL` | (exige `LLM_MODEL`) | Cualquier API compatible con OpenAI (Ollama, LM Studio). |

`LLM_MODEL` pisa el modelo por defecto. Los proveedores distintos de `anthropic` pasan por un
adaptador compatible con OpenAI (`src/chatbot/llm_openai.py`, `docs/decisiones/HANK-ADR-049`) y
requieren el extra `proveedores`. Los modelos y los límites gratuitos cambian seguido:
confirmalos en la consola de cada proveedor. Los modelos gratuitos suelen elegir peor las tools
y escribir peor el SQL que Claude.

## Datos

El repo incluye dos datasets reales de un grupo CREA, **anonimizados**: los nombres de los campos
son ficticios. El `.env.example` ya apunta a ellos con rutas relativas a la raíz del proyecto.

| Variable | Archivo | Contenido |
|---|---|---|
| `CSV_PATH` | `data/tasas_crecimiento_tapalqueii.csv` | ~176.000 registros de tasa de crecimiento por lote |
| `PRECIP_CSV_PATH` | `data/Campo_precipitaciones_2018-2026.csv` | ~20.000 registros de lluvia diaria por campo (2018–2026) |

### Tasas de crecimiento

```
Fecha, Campo, Lote, Recurso, Kg MS ha/día, Superficie ha
```

- `Fecha`: fecha del registro (`YYYY-MM-DD`).
- `Campo`, `Lote`: identificadores del establecimiento (nombres de campo ficticios).
- `Recurso`: tipo de recurso forrajero (campo natural, pasturas implantadas, verdeos,
  promociones de raigrás — ver `src/chatbot/prompt/` para el vocabulario completo).
- `Kg MS ha/día`: tasa de crecimiento de materia seca.
- `Superficie ha`: superficie del lote en hectáreas.

### Precipitaciones (opcional)

Lluvia diaria por campo (columnas `CAMPO`, `lat`, `lon`, `fecha` como `YYYYMMDD` y `milimetros`).
Se carga como la tabla `precipitaciones` y se cruza con `tasas` por `Campo` y período. Si el
archivo no existe, la app avisa y usa solo tasas.

### Datos propios y dataset sintético

Para usar otros datos, apuntá `CSV_PATH` / `PRECIP_CSV_PATH` en el `.env` a archivos CSV o XLSX
con columnas equivalentes; la codificación (UTF-8, cp1252, latin-1) se detecta sola. Si
`CSV_PATH` queda vacío se usa `data/sample.csv`, un dataset **sintético** con el mismo esquema
(más una columna `CREA`), generado con un script del toolkit de desarrollo interno
(`make_agrobot_sample.py`, semilla fija = 42, determinista) que no forma parte de esta publicación.

## Uso

Preguntas de ejemplo (ver el listado completo en
[`docs/preguntas/00-preguntas_ejemplo.md`](docs/preguntas/00-preguntas_ejemplo.md)):

- "¿Cuál es la tasa de crecimiento promedio (Kg MS/ha/día) por tipo de recurso forrajero?"
- "¿Cómo evolucionó la tasa de crecimiento promedio a lo largo del tiempo?"
- "¿Qué campo tiene el mejor rendimiento forrajero promedio?"
- "¿Cuántos animales puede soportar el lote X en este período?"
- "¿Cómo se comparan las tasas de crecimiento promedio entre campañas?"
- "¿Qué proporción de la superficie total corresponde a cada tipo de recurso?"

### Tests

```bash
pytest -q
```

Los tests de `data.py` y `charts/` no requieren API key.

## Observabilidad con MLflow (opcional)

Con `MLFLOW_TRACKING_URI` definido, cada llamada al LLM queda trazada en MLflow (entrada,
salida, tokens y latencia) vía *autolog*: `mlflow.anthropic.autolog()` con Anthropic y
`mlflow.openai.autolog()` con el resto de los proveedores (`docs/decisiones/HANK-ADR-048`).
Vacío, MLflow ni se importa.

```bash
# En otra terminal, con el entorno activado (requiere el extra `observabilidad`)
mlflow ui --port 5001
```

El `.env.example` ya trae `MLFLOW_TRACKING_URI=http://localhost:5001`; las trazas quedan en el
experimento `MLFLOW_EXPERIMENT` (default `Trace_AgroBot`) y se ven en http://localhost:5001.
Para usar la app sin MLflow, dejá `MLFLOW_TRACKING_URI` vacío o comentado.

## Estructura del código

```
src/chatbot/
  config.py      carga .env (proveedor, API key, modelo, rutas de datos, MLflow)
  llm.py         cliente del LLM según LLM_PROVIDER + autolog de MLflow
  llm_openai.py  adaptador OpenAI-compatible con la interfaz messages.create de Anthropic
  data.py        lectura robusta de CSV/XLSX (tasas y precipitaciones) + resumen de esquema
  warehouse.py   DuckDB en memoria para consultar_sql (solo SELECT)
  agent.py       orquestación query -> tool_use / consultar_sql -> explicación
  service.py     frontera UI <-> lógica: load_dataset() y ask() -> Reply
  ui_theme.py    estilos de la interfaz Streamlit
  prompt/        system prompt, organizado por secciones (filtros, gráficos, soporte
                 animal, ganadería, clima, límites, recursos, temporal, valores, conversación)
  charts/        tools predefinidas de graficado (bar_chart, line_chart, scatter_plot,
                 histogram, pie_chart, soporte_animal) + validación de parámetros
app.py           UI Streamlit (chat con historial de sesión; usa service.py)
```

Tres capas: UI (`app.py`, `ui_theme.py`) → `service.py` → lógica de IA (`agent`, `charts`,
`prompt`, `llm`) y datos (`data`, `warehouse`, `config`) (`docs/decisiones/HANK-ADR-050`).

## Documentación

- `docs/api_src_chatbot.md` — referencia de la API interna (`src/chatbot/`).
- `docs/flujo_producto.md` — flujo end-to-end del producto, con diagrama.
- `docs/presentaciones/` — consignas del TP y propuesta.
- `docs/preguntas/` — golden set de preguntas de ejemplo y su cobertura actual.
- `docs/decisiones/` — decisiones de arquitectura de producto (ADR).

## Nota

Este repositorio se genera automáticamente por export desde un toolkit de desarrollo interno que no forma parte de esta publicación.

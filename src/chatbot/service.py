"""Capa entre la UI y la lógica de IA: la UI solo dibuja lo que devuelve `ask`."""

import io
import sys
import traceback
from dataclasses import dataclass

import matplotlib.pyplot as plt
import pandas as pd

from chatbot import config
from chatbot.agent import answer
from chatbot.charts import ChartError
from chatbot.data import load_datasets
from chatbot.warehouse import Warehouse

MAX_QUERY_LEN = 2000


class DatasetError(Exception):
    """Falla al cargar los datos; el mensaje es apto para mostrar al usuario."""


@dataclass(frozen=True)
class Reply:
    kind: str  # "chart" | "text" | "invalid" | "error"
    text: str
    image_png: bytes | None = None
    tool_call: dict | None = None


@dataclass(frozen=True)
class Dataset:
    dfs: dict[str, pd.DataFrame]
    schema: str
    warehouse: Warehouse

    @property
    def caption(self) -> str:
        nombres = {"tasas": config.CSV_PATH.name, "precipitaciones": config.PRECIP_CSV_PATH.name}
        return "Datasets: " + " · ".join(
            f"{nombres.get(k, k)} — {len(v)} filas" for k, v in self.dfs.items()
        )


def load_dataset() -> Dataset:
    try:
        dfs, schema = load_datasets()
        return Dataset(dfs, schema, Warehouse.from_datasets(dfs))
    except FileNotFoundError as exc:
        print(f"ERROR: CSV no encontrado: {config.CSV_PATH}", file=sys.stderr)
        raise DatasetError(
            "No se pudo cargar el dataset. Verificá la configuración del servidor."
        ) from exc
    except Exception as exc:
        traceback.print_exc(file=sys.stderr)
        raise DatasetError("Error al cargar el dataset. Contactá al administrador.") from exc


def ask(query: str, dataset: Dataset, history: list[dict]) -> Reply:
    query = (query or "").strip()
    if not query:
        return Reply("invalid", "El mensaje no puede estar vacío.")
    if len(query) > MAX_QUERY_LEN:
        return Reply(
            "invalid",
            f"El mensaje es demasiado largo ({len(query)} caracteres). El máximo es {MAX_QUERY_LEN}.",
        )
    try:
        fig, text, tool_call = answer(
            query, dataset.dfs, dataset.schema, history=history, warehouse=dataset.warehouse
        )
    except ChartError:
        traceback.print_exc(file=sys.stderr)
        return Reply(
            "error",
            "No se pudo generar el gráfico con los parámetros solicitados. Intentá reformular la pregunta.",
        )
    except RuntimeError:
        traceback.print_exc(file=sys.stderr)
        return Reply("error", "Ocurrió un error al procesar tu consulta. Intentá de nuevo.")
    except Exception:
        traceback.print_exc(file=sys.stderr)
        return Reply("error", "Ocurrió un error inesperado. Intentá de nuevo.")
    if fig is None:
        return Reply("text", text, tool_call=tool_call)
    try:
        config.OUTPUT_DIR.mkdir(exist_ok=True)
        fig.savefig(config.OUTPUT_DIR / "ultimo_grafico.png")
        buf = io.BytesIO()
        fig.savefig(buf, format="png")
        return Reply("chart", text, buf.getvalue(), tool_call)
    except Exception:
        traceback.print_exc(file=sys.stderr)
        return Reply("error", "Ocurrió un error inesperado. Intentá de nuevo.")
    finally:
        plt.close(fig)

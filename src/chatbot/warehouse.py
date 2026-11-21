"""Almacén SQL: los DataFrames de `data.load_datasets()` cargados en DuckDB (en memoria).

Tras cargar, la conexión se bloquea: sin acceso a archivos y sin cambios de configuración.
Las consultas del agente solo pueden ser un único `SELECT` (HANK-ADR-047). Tablas: `tasas` y
`precipitaciones` (esta última solo si existe su CSV); las columnas con espacios o tildes van
entre comillas dobles, p.ej. `"Precipitación mm"`.
"""

import threading
from dataclasses import dataclass

import duckdb
import pandas as pd

from .data import schema_summary

MAX_ROWS = 20_000
QUERY_TIMEOUT_S = 15
MEMORY_LIMIT = "1GB"


class SqlError(ValueError):
    """Consulta SQL inválida o no permitida; el mensaje es apto para devolver al modelo."""


@dataclass(frozen=True)
class TableInfo:
    name: str
    rows: int
    schema: str


class Warehouse:
    def __init__(self, tables: dict[str, pd.DataFrame]):
        if not tables:
            raise ValueError("El almacén necesita al menos una tabla.")
        self._info: dict[str, TableInfo] = {}
        self._con = duckdb.connect(":memory:")
        for name, df in tables.items():
            df = df.copy()
            if "Fecha" in df.columns:
                df["MesNum"] = pd.to_datetime(df["Fecha"]).dt.month
            self._con.register("_carga", df)
            self._con.execute(f'CREATE TABLE "{name}" AS SELECT * FROM _carga')
            self._con.unregister("_carga")
            self._info[name] = TableInfo(name, len(df), schema_summary(df))
        # Bloqueo: sin lectura/escritura de archivos y sin poder revertir esta configuración.
        self._con.execute(f"SET memory_limit = '{MEMORY_LIMIT}'")
        self._con.execute("SET enable_external_access = false")
        self._con.execute("SET lock_configuration = true")

    @classmethod
    def from_datasets(cls, dfs: dict[str, pd.DataFrame]) -> "Warehouse":
        return cls(dfs)

    @property
    def tables(self) -> dict[str, TableInfo]:
        return dict(self._info)

    def schema_text(self) -> str:
        """Descripción de las tablas para el system prompt."""
        return "\n\n".join(
            f"### Tabla `{i.name}`\n{i.schema}" for i in self._info.values()
        )

    def caption(self) -> str:
        partes = [f"{i.name} ({i.rows:,} filas)".replace(",", ".") for i in self._info.values()]
        return "Tablas: " + ", ".join(partes)

    def query(self, sql: str) -> pd.DataFrame:
        """Ejecuta un único SELECT y devuelve el resultado. Lanza `SqlError`."""
        sql = (sql or "").strip().rstrip(";").strip()
        if not sql:
            raise SqlError("La consulta SQL está vacía.")
        cur = self._con.cursor()  # un cursor por consulta: la conexión no es thread-safe
        try:
            try:
                statements = cur.extract_statements(sql)
            except duckdb.Error as e:
                raise SqlError(f"SQL inválido: {e}") from e
            if len(statements) != 1:
                raise SqlError("Ejecutá una única sentencia SELECT por llamada.")
            if statements[0].type != duckdb.StatementType.SELECT:
                raise SqlError("Solo se permiten consultas SELECT (o WITH ... SELECT).")

            timer = threading.Timer(QUERY_TIMEOUT_S, cur.interrupt)
            timer.start()
            try:
                res = cur.execute(sql)
                chunks, total = [], 0
                while total <= MAX_ROWS:  # sin materializar el resultado entero
                    chunk = res.fetch_df_chunk()
                    if chunk.empty:
                        if not chunks:
                            chunks.append(chunk)
                        break
                    chunks.append(chunk)
                    total += len(chunk)
            except duckdb.Error as e:
                raise SqlError(f"Error al ejecutar el SQL: {e}") from e
            finally:
                timer.cancel()
        finally:
            cur.close()

        if total > MAX_ROWS:
            raise SqlError(
                f"El resultado supera el máximo de {MAX_ROWS} filas. "
                "Agregá filtros, agrupá/agregá los datos o usá LIMIT."
            )
        return pd.concat(chunks, ignore_index=True)

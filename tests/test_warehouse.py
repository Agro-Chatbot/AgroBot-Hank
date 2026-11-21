"""Tests para chatbot.warehouse: carga de tablas en DuckDB y consultas seguras."""

import duckdb
import pandas as pd
import pytest

from chatbot import warehouse
from chatbot.data import enrich_temporal
from chatbot.warehouse import MAX_ROWS, SqlError, Warehouse


@pytest.fixture
def dfs():
    tasas = enrich_temporal(
        pd.DataFrame(
            {
                "Fecha": pd.to_datetime(["2025-01-05", "2025-01-10", "2025-01-05"]),
                "Campo": ["Santa Fé", "Santa Fé", "La Loma"],
                "Lote": ["1", "1", "2"],
                "Kg MS ha/día": [20.0, 30.0, None],
            }
        )
    )
    precip = enrich_temporal(
        pd.DataFrame(
            {
                "Fecha": pd.to_datetime(["2025-01-01", "2025-01-06", "2025-01-01"]),
                "Campo": ["Santa Fé", "Santa Fé", "La Loma"],
                "Precipitación mm": [10.0, 5.0, 2.0],
            }
        )
    )
    return {"tasas": tasas, "precipitaciones": precip}


@pytest.fixture
def wh(dfs):
    return Warehouse.from_datasets(dfs)


def test_tablas_y_mesnum(wh):
    assert set(wh.tables) == {"tasas", "precipitaciones"}
    cols = wh.query("select * from precipitaciones").columns
    assert {"Campo", "Fecha", "Precipitación mm", "Anio", "MesNum", "Estacion", "Mes"} <= set(cols)
    assert wh.query("select distinct MesNum from tasas").MesNum[0] == 1


def test_no_modifica_dataframes_originales(dfs):
    Warehouse.from_datasets(dfs)
    assert "MesNum" not in dfs["tasas"].columns


def test_una_sola_tabla():
    df = pd.DataFrame({"Campo": ["A"], "x": [1.0]})
    assert len(Warehouse.from_datasets({"tasas": df}).query("select * from tasas")) == 1


def test_cruce_por_periodo(wh):
    r = wh.query(
        """select avg(t."Kg MS ha/día") tasa, any_value(p.mm) mm
           from tasas t
           join (select Campo, Anio, MesNum, sum("Precipitación mm") mm
                 from precipitaciones group by all) p
             on t.Campo = p.Campo and t.Anio = p.Anio and t.MesNum = p.MesNum
           where t.Campo = 'Santa Fé'"""
    )
    assert r.tasa[0] == 25.0 and r.mm[0] == 15.0


def test_with_cte_permitido(wh):
    assert len(wh.query("with x as (select 1 a) select * from x")) == 1


def test_punto_y_coma_final_permitido(wh):
    assert len(wh.query("select 1 a;")) == 1


@pytest.mark.parametrize(
    "sql",
    [
        "",
        "   ",
        "insert into tasas select * from tasas",
        "drop table tasas",
        "create table x as select 1",
        "update tasas set Lote = '9'",
        "delete from tasas",
        "select 1; select 2",
        "copy tasas to 'x.csv'",
        "attach 'x.db'",
        "install httpfs",
        "set enable_external_access = true",
        "pragma version",
    ],
)
def test_sentencias_no_permitidas(wh, sql):
    with pytest.raises(SqlError):
        wh.query(sql)


def test_sin_acceso_a_archivos(wh, tmp_path):
    f = tmp_path / "a.csv"
    f.write_text("a\n1\n")
    with pytest.raises(SqlError):
        wh.query(f"select * from read_csv('{f.as_posix()}')")


def test_sql_invalido_y_tabla_inexistente(wh):
    with pytest.raises(SqlError):
        wh.query("selec 1")
    with pytest.raises(SqlError):
        wh.query("select * from no_existe")


def test_resultado_demasiado_grande(wh):
    with pytest.raises(SqlError, match="LIMIT"):
        wh.query(f"select * from range({MAX_ROWS + 1})")


def test_schema_text_y_caption(wh):
    assert "Tabla `tasas`" in wh.schema_text()
    assert "Santa Fé" in wh.schema_text()
    assert "tasas (3 filas)" in wh.caption()


def test_resultado_grande_exacto_en_limite(wh):
    assert len(wh.query(f"select * from range({MAX_ROWS})")) == MAX_ROWS


def test_memory_limit_configurado(wh):
    assert wh._con.execute("select current_setting('memory_limit')").fetchone()[0]
    with pytest.raises(duckdb.Error):
        wh._con.execute("SET memory_limit = '10GB'")


def test_timeout(wh, monkeypatch):
    monkeypatch.setattr(warehouse, "QUERY_TIMEOUT_S", 0.2)
    with pytest.raises(SqlError):
        wh.query(
            "select count(*) from range(100000000) a cross join range(100000000) b"
        )

"""Tests de lectura robusta de codificaciones (read_csv_robust / read_table_file)."""

import pandas as pd
import pytest

from chatbot.data import read_csv_robust, read_table_file


def test_encabezado_cp1252_y_datos_utf8(tmp_path):
    f = tmp_path / "mixto.csv"
    f.write_bytes("CAMPO,año\r\n".encode("cp1252") + "Santa Fé,2020\r\n".encode("utf-8"))
    df = read_csv_robust(f)
    assert list(df.columns) == ["CAMPO", "año"]
    assert df["CAMPO"].tolist() == ["Santa Fé"]


@pytest.mark.parametrize("encoding", ["utf-8", "utf-8-sig", "cp1252", "latin-1"])
def test_codificaciones_comunes(tmp_path, encoding):
    f = tmp_path / "x.csv"
    f.write_bytes("Campo,Kg MS ha/día\nSanta Fé,1.5\n".encode(encoding))
    df = read_csv_robust(f)
    assert list(df.columns) == ["Campo", "Kg MS ha/día"]
    assert df["Campo"].iloc[0] == "Santa Fé"


def test_excel_prefiere_hoja_datos(tmp_path):
    pytest.importorskip("openpyxl")
    f = tmp_path / "t.xlsx"
    with pd.ExcelWriter(f) as w:
        pd.DataFrame().to_excel(w, sheet_name="Hoja1", index=False)
        pd.DataFrame({"Campo": ["A"], "v": [1]}).to_excel(w, sheet_name="datos", index=False)
    assert read_table_file(f)["Campo"].tolist() == ["A"]


def test_excel_sin_hoja_datos_usa_primera_con_contenido(tmp_path):
    pytest.importorskip("openpyxl")
    f = tmp_path / "t.xlsx"
    with pd.ExcelWriter(f) as w:
        pd.DataFrame().to_excel(w, sheet_name="Vacia", index=False)
        pd.DataFrame({"x": [1, 2]}).to_excel(w, sheet_name="Otra", index=False)
    assert len(read_table_file(f)) == 2

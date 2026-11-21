"""La interfaz (app.py) debe conservar la caja de preguntas durante toda la conversación."""

from pathlib import Path
from types import SimpleNamespace

from streamlit.testing.v1 import AppTest

from chatbot import service

APP = str(Path(__file__).resolve().parents[1] / "app.py")


def _app(monkeypatch, ask=None):
    llamadas = []

    def _ask(q, ds, history=None):
        llamadas.append((q, [dict(h) for h in history]))
        return service.Reply("text", f"resp {q}")

    monkeypatch.setattr(service, "load_dataset", lambda: SimpleNamespace(caption="Datasets de prueba"))
    monkeypatch.setattr(service, "ask", ask or _ask)
    at = AppTest.from_file(APP, default_timeout=60).run()
    return at, llamadas


def test_inicio_muestra_la_caja_de_preguntas(monkeypatch):
    at, _ = _app(monkeypatch)
    assert not at.exception
    assert len(at.chat_input) == 1
    assert at.session_state.history == []


def test_tras_la_primera_pregunta_sigue_habiendo_caja_de_preguntas(monkeypatch):
    at, _ = _app(monkeypatch)
    at.chat_input[0].set_value("hola").run()
    assert not at.exception
    assert at.session_state.history[0]["query"] == "hola"
    assert len(at.chat_input) == 1


def test_una_segunda_pregunta_tambien_se_responde(monkeypatch):
    at, _ = _app(monkeypatch)
    at.chat_input[0].set_value("primera").run()
    at.chat_input[0].set_value("segunda").run()
    assert [h["query"] for h in at.session_state.history] == ["primera", "segunda"]


def test_la_segunda_pregunta_recibe_el_historial(monkeypatch):
    at, llamadas = _app(monkeypatch)
    at.chat_input[0].set_value("primera").run()
    at.chat_input[0].set_value("segunda").run()
    assert llamadas[0][1] == []
    assert [h["query"] for h in llamadas[1][1]] == ["primera"]
    assert llamadas[1][1][0]["text"] == "resp primera"


def test_click_en_un_acceso_rapido_lanza_la_pregunta(monkeypatch):
    at, llamadas = _app(monkeypatch)
    at.button(key="acc_Lluvias y clima").click().run()
    assert not at.exception
    assert llamadas[0][0] == "¿Cuánto llovió este mes en cada campo?"
    assert len(at.session_state.history) == 1
    assert len(at.chat_input) == 1

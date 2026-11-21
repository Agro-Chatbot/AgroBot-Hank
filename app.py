"""UI Streamlit. Solo dibuja: toda la lógica vive en `chatbot.service`."""

import streamlit as st

from chatbot import service, ui_theme

st.set_page_config(page_title="AgroBot", page_icon="🌾", layout="centered")
st.markdown(ui_theme.THEME_CSS + ui_theme.fondo_css(), unsafe_allow_html=True)

EJEMPLOS = [
    "¿Cuánto llovió en 2025 en cada campo?",
    "¿Qué lotes tienen las mayores tasas de crecimiento promedio?",
    "¿Cuál es la tasa de crecimiento promedio por tipo de recurso forrajero?",
    "¿Qué proporción de la superficie total corresponde a cada tipo de recurso?",
]
ACCESOS = [
    (
        "Balance forrajero",
        ":material/bar_chart:",
        "¿Cómo viene la producción de forraje este mes comparada con el mismo mes del año pasado?",
    ),
    ("Lluvias y clima", ":material/water_drop:", "¿Cuánto llovió este mes en cada campo?"),
    (
        "Requerimientos",
        ":material/assignment:",
        "¿Cuántas raciones por día estoy produciendo en cada campo?",
    ),
    (
        "Mis lotes",
        ":material/location_on:",
        "¿Cuántos lotes tiene cada campo y cuántas hectáreas?",
    ),
]
PLACEHOLDER = "Pregúntale a AgroBot"
AVATAR_USUARIO = "🧑‍🌾"
AVATAR_BOT = "🌾"


@st.cache_resource
def _load():
    return service.load_dataset()


try:
    dataset = _load()
except service.DatasetError as e:
    st.error(str(e))
    st.stop()

if "history" not in st.session_state:
    st.session_state.history = []


def _preguntar_ejemplo(texto: str) -> None:
    st.session_state.pending_query = texto


def _render(texto: str, kind: str = "text", image_png: bytes | None = None) -> None:
    if kind == "invalid":
        st.warning(texto)
    elif kind == "error":
        st.error(texto)
    else:
        if image_png is not None:
            st.image(image_png, use_container_width=True)
        st.write(texto)


def _cabecera_chat() -> None:
    """Marca compacta y fondo más oscuro mientras hay una conversación en curso."""
    st.markdown(
        ui_theme.brand_html(compact=True) + ui_theme.fondo_css(oscuro=True),
        unsafe_allow_html=True,
    )


def _faq() -> None:
    with st.container(key="faq"):
        with st.popover("Preguntas más frecuentes"):
            with st.container(key="ejemplos"):
                for texto in EJEMPLOS:
                    st.button(texto, key=f"ej_{texto}", on_click=_preguntar_ejemplo, args=(texto,))


def _accesos() -> None:
    with st.container(key="accesos"):
        for fila in (ACCESOS[:2], ACCESOS[2:]):
            for col, (titulo, icono, pregunta) in zip(st.columns(2), fila):
                col.button(
                    titulo,
                    icon=icono,
                    key=f"acc_{titulo}",
                    on_click=_preguntar_ejemplo,
                    args=(pregunta,),
                )


pending = st.session_state.pop("pending_query", None)
bienvenida = not st.session_state.history and not pending
query = pending

if bienvenida:
    inicio = st.empty()
    with inicio.container():
        st.markdown(ui_theme.brand_html() + ui_theme.headline_html(), unsafe_allow_html=True)
        with st.container(key="home"):
            query = st.chat_input(PLACEHOLDER, key="q_home")
        _faq()
        _accesos()
    if query:
        inicio.empty()
        _cabecera_chat()
        # La caja de preguntas fija (abajo) tiene que existir también en esta ejecución;
        # si no, desaparece hasta que el usuario recarga la página.
        st.chat_input(PLACEHOLDER, key="q_chat")
else:
    _cabecera_chat()
    _faq()
    query = st.chat_input(PLACEHOLDER, key="q_chat") or pending

for item in st.session_state.history:
    with st.chat_message("user", avatar=AVATAR_USUARIO):
        st.write(item["query"])
    with st.chat_message("assistant", avatar=AVATAR_BOT):
        _render(item["text"], image_png=item["img_bytes"])

if query:
    query = query.strip()
    if query and len(query) <= service.MAX_QUERY_LEN:
        with st.chat_message("user", avatar=AVATAR_USUARIO):
            st.write(query)
    with st.chat_message("assistant", avatar=AVATAR_BOT):
        with st.spinner("Buscando en tus datos..."):
            reply = service.ask(query, dataset, st.session_state.history)
        _render(reply.text, reply.kind, reply.image_png)
    if reply.kind in ("chart", "text"):
        st.session_state.history.append(
            {
                "query": query,
                "img_bytes": reply.image_png,
                "text": reply.text,
                "tool_call": reply.tool_call,
            }
        )

with st.expander("Sobre los datos"):
    st.caption(dataset.caption)
    st.caption(
        "Las respuestas las genera una IA a partir de tus datos. Verificá las cifras "
        "importantes antes de tomar decisiones."
    )

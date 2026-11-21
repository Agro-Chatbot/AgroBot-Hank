"""Estilo visual de la app ("Pampa": verde pino + ámbar): tokens CSS, reglas sobre componentes
de Streamlit y piezas de la portada.

`app.py` inyecta ``THEME_CSS`` (y ``fondo_css()``) una sola vez, vía
`st.markdown(..., unsafe_allow_html=True)`, inmediatamente después de `st.set_page_config`, y
dibuja la marca con `brand_html` y el titular con `headline_html`. Los colores base también
están en `.streamlit/config.toml` (tema nativo de Streamlit): si se cambia la paleta, hay que
cambiarla en los dos lugares.

Fondo con foto: si existe `static/fondo.(jpg|jpeg|png|webp)` se usa en la parte superior de la
pantalla y se funde hacia el verde pino con un degradé; sin foto, el fondo es verde pino liso.

Un solo diseño para PC y celular: las reglas `@media (max-width: 640px)` lo adaptan al ancho.

Los selectores `data-testid` y las clases `st-key-*` están verificados para Streamlit 1.66 y
pueden cambiar entre versiones.
"""

from pathlib import Path

STATIC_DIR = Path(__file__).resolve().parents[2] / "static"
FONDO_EXTENSIONES = ("jpg", "jpeg", "png", "webp")

THEME_CSS = """
<style>
@import url("https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700&family=Fraunces:wght@600;700&display=swap");

/* AgroBot — tokens "Pampa" (verde pino + ámbar) */
:root {
  --color-primary: #e3a32e;
  --color-primary-hover: #f0b848;
  --color-primary-contrast: #1a3f2e;
  --color-accent: #e3a32e;
  --color-bg-page: #1a3f2e;
  --color-bg-surface: #235239;
  --color-bg-muted: #1d4630;
  --color-text: #ffffff;
  --color-text-secondary: #d3e3d0;
  --color-text-muted: #a9c3a8;
  --color-link: #f0b848;
  --color-border: rgba(255, 255, 255, 0.16);
  --color-border-strong: rgba(255, 255, 255, 0.32);
  --color-focus: #e3a32e;
  --color-success: #1a7f37;
  --color-success-bg: #eef8f0;
  --color-warning: #7a5200;
  --color-warning-bg: #fff4d6;
  --color-error: #b42318;
  --color-error-bg: #fdecec;
  --font-body: "DM Sans", system-ui, -apple-system, "Segoe UI", sans-serif;
  --font-heading: "Fraunces", Georgia, "Times New Roman", serif;
  --font-mono: ui-monospace, SFMono-Regular, Menlo, monospace;
  --font-size-sm: 0.875rem;
  --font-size-base: 16px;
  --font-size-lg: 1.125rem;
  --font-size-xl: 1.375rem;
  --font-size-2xl: 1.75rem;
  --font-size-3xl: 2.25rem;
  --line-height-base: 1.6;
  --line-height-heading: 1.15;
  --font-weight-normal: 400;
  --font-weight-semibold: 500;
  --font-weight-bold: 700;
  --space-1: 0.25rem;
  --space-2: 0.5rem;
  --space-3: 1rem;
  --space-4: 1.5rem;
  --space-5: 2rem;
  --space-6: 3rem;
  --space-7: 4rem;
  --space-8: 6rem;
  --max-width-content: 680px;
  --max-width-wide: 1120px;
  --sidebar-width: 240px;
  --navbar-height: 56px;
  --padding-x-page: 1.5rem;
  --padding-y-page: 3rem;
  --radius-sm: 6px;
  --radius-md: 14px;
  --radius-lg: 22px;
  --radius-pill: 999px;
  --border-width: 1px;
  --shadow-sm: 0 1px 3px rgba(0, 0, 0, 0.18);
  --shadow-md: 0 8px 24px rgba(0, 0, 0, 0.28);
  --transition-fast: 150ms ease;
}

html, body, [data-testid="stApp"] {
  font-family: var(--font-body);
  color: var(--color-text);
}

/* Fondo: verde pino liso (con foto, ver fondo_css) */
[data-testid="stApp"] {
  isolation: isolate;
  background: var(--color-bg-page);
}

/* Se ocultan el pie "Made with Streamlit" y el fondo de la barra superior. */
footer { visibility: hidden; }
[data-testid="stHeader"] { background: transparent; }
.block-container { padding-top: 1.5rem; }

/* Marca y titular */
.brand {
  display: flex;
  width: fit-content;
  margin: 0 auto;
  align-items: center;
  gap: 0.9rem;
  padding: 0.35rem 1.2rem 0.35rem 0.35rem;
  border-radius: var(--radius-pill);
  background: rgba(26, 63, 46, 0.5);
  backdrop-filter: blur(6px);
}
.brand-logo {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 3.4rem;
  height: 3.4rem;
  border-radius: 16px;
  background: var(--color-accent);
  box-shadow: var(--shadow-sm);
}
.brand-name {
  font-family: var(--font-heading);
  font-size: 2.4rem;
  font-weight: 700;
  line-height: 1;
  color: #ffffff;
  text-shadow: 0 2px 8px rgba(0, 0, 0, 0.45);
}
.brand-name b { color: var(--color-accent); font-weight: 700; }
.brand-logo svg { width: 58%; height: 58%; }
.brand.compact .brand-logo { width: 2.4rem; height: 2.4rem; border-radius: 12px; }
.brand.compact .brand-name { font-size: 1.7rem; }
.brand.compact { margin-bottom: var(--space-3); }

.hero-spacer { height: 38vh; min-height: 150px; }
.headline {
  margin: 0 0 var(--space-3);
  font-family: var(--font-heading);
  font-size: 2.7rem;
  font-weight: 700;
  line-height: var(--line-height-heading);
  color: #ffffff;
  text-shadow: 0 2px 10px rgba(0, 0, 0, 0.5);
}

/* Caja de preguntas: tarjeta blanca protagonista (inicio y chat) */
[data-testid="stChatInput"] {
  background: #ffffff;
  border: none;
  border-radius: var(--radius-pill);
  box-shadow: var(--shadow-md);
}
[data-testid="stChatInput"] > div,
[data-testid="stChatInput"] textarea {
  background: transparent;
  color: #1a3f2e;
}
[data-testid="stChatInput"] textarea::placeholder { color: #6b7b72; opacity: 1; }
[data-testid="stChatInputSubmitButton"] {
  width: 2.9rem;
  height: 2.9rem;
  border-radius: 50%;
  color: #1a3f2e;
  background: var(--color-accent);
}
[data-testid="stChatInputSubmitButton"]:hover { background: var(--color-primary-hover); }
[data-testid="stChatInputTextArea"]:focus-visible {
  outline: 2px solid var(--color-focus);
  outline-offset: 2px;
  transition: outline-color var(--transition-fast);
}
/* Barra inferior del chat en curso: se funde con el verde pino */
[data-testid="stBottom"],
[data-testid="stBottom"] > div {
  background: linear-gradient(to top, #1a3f2e 55%, rgba(26, 63, 46, 0));
}

/* "Preguntas frecuentes": botón translúcido bajo la caja de preguntas */
.st-key-faq button {
  color: #ffffff;
  text-shadow: 0 1px 3px rgba(0, 0, 0, 0.5);
  border: var(--border-width) solid var(--color-border-strong);
  border-radius: var(--radius-pill);
  background: rgba(35, 82, 57, 0.7);
  transition: border-color var(--transition-fast), background var(--transition-fast);
}
.st-key-faq button:hover {
  border-color: var(--color-accent);
  background: rgba(35, 82, 57, 0.95);
}
.st-key-ejemplos button {
  width: 100%;
  justify-content: flex-start;
  text-align: left;
  color: #ffffff;
  border: var(--border-width) solid var(--color-border-strong);
  border-radius: var(--radius-md);
  background: rgba(35, 82, 57, 0.7);
}
.st-key-ejemplos button:hover { border-color: var(--color-accent); }
.st-key-ejemplos button p { font-size: 0.95rem; color: #ffffff; }

/* Accesos rápidos: grilla 2x2 de botones de 56 px (también en celular) */
.st-key-accesos [data-testid="stHorizontalBlock"] { flex-wrap: nowrap; gap: 0.75rem; }
.st-key-accesos [data-testid="stColumn"] { min-width: 0; flex: 1 1 0; }
.st-key-accesos [data-testid="stElementContainer"],
.st-key-accesos [data-testid="stButton"] { width: 100%; }
.st-key-accesos button {
  width: 100%;
  min-height: 3.5rem;
  justify-content: flex-start;
  gap: 0.6rem;
  padding: 0 1rem;
  color: #ffffff;
  border: var(--border-width) solid var(--color-border-strong);
  border-radius: var(--radius-md);
  background: rgba(35, 82, 57, 0.7);
  transition: border-color var(--transition-fast), background var(--transition-fast);
}
.st-key-accesos button:hover {
  border-color: var(--color-accent);
  background: rgba(35, 82, 57, 0.95);
}
.st-key-accesos button > div { justify-content: flex-start; width: 100%; }
.st-key-accesos button [data-testid="stIconMaterial"] { color: var(--color-accent); }
.st-key-accesos button p { font-weight: var(--font-weight-semibold); color: #ffffff; }

.pie {
  margin: var(--space-3) 0 var(--space-2);
  text-align: center;
  font-size: var(--font-size-sm);
  color: var(--color-text-muted);
}

/* Turnos del chat como tarjetas translúcidas */
[data-testid="stChatMessage"] {
  margin-bottom: var(--space-3);
  padding: 1rem 1.2rem;
  border: var(--border-width) solid var(--color-border);
  border-radius: var(--radius-md);
  background: rgba(26, 63, 46, 0.55);
  backdrop-filter: blur(3px);
  box-shadow: var(--shadow-sm);
  text-shadow: 0 1px 3px rgba(0, 0, 0, 0.5);
}

/* Tablas anchas dentro de una respuesta: tamaño menor y desplazamiento horizontal */
[data-testid="stChatMessage"] [data-testid="stMarkdownContainer"] table {
  display: block;
  max-width: 100%;
  overflow-x: auto;
  font-size: 0.85rem;
}

/* Los gráficos salen con fondo crema: se muestran como tarjeta con sombra suave */
[data-testid="stImage"] img {
  border-radius: var(--radius-md);
  background: #f2ecdc;
  box-shadow: 0 10px 28px rgba(0, 0, 0, 0.28);
}

/* Contraste AA de st.warning / st.error (cada alerta con su propio fondo claro).
   --color-warning #7a5200 sobre --color-warning-bg #fff4d6 → 6.6:1
   --color-error #b42318 sobre --color-error-bg #fdecec → 5.76:1 */
[data-testid="stAlertContainer"]:has([data-testid="stAlertContentWarning"]) {
  background-color: var(--color-warning-bg);
}
[data-testid="stAlertContentWarning"] {
  color: var(--color-warning);
}
[data-testid="stAlertContainer"]:has([data-testid="stAlertContentError"]) {
  background-color: var(--color-error-bg);
}
[data-testid="stAlertContentError"] {
  color: var(--color-error);
}

/* Información técnica de los datos (dentro de "Sobre los datos") */
[data-testid="stCaptionContainer"] {
  font-family: var(--font-mono);
  font-size: var(--font-size-sm);
  color: var(--color-text-secondary);
}
[data-testid="stExpander"] {
  border-color: var(--color-border);
  background: rgba(26, 63, 46, 0.5);
  border-radius: var(--radius-md);
}

@media (max-width: 640px) {
  .block-container { padding-left: 1rem; padding-right: 1rem; }
  .brand-name { font-size: 2rem; }
  .headline { font-size: 2.1rem; }
}

/* PC: la foto es más ancha que alta, así que el titular baja para dejar ver los animales,
   y los accesos rápidos (pensados para el celular) se ocultan. */
@media (min-width: 641px) {
  .hero-spacer { height: 30vw; max-height: 48vh; }
  .st-key-accesos { display: none; }
}
</style>
"""


def fondo_css(oscuro: bool = False) -> str:
    """CSS de la foto de fondo (`static/fondo.*`) en la parte alta, o vacío si no hay foto.

    `oscuro` la funde antes con el verde pino (chat en curso), para que se lean los mensajes.
    En celular la foto cubre el 80% de la altura; en PC se ajusta al ancho y se sube un poco,
    y su borde inferior coincide con el final del degradé (verde pino liso)."""
    pino = "26, 63, 46"
    if oscuro:
        movil = f"rgba({pino}, 0.55) 0%, rgba({pino}, 0.8) 40%, #1a3f2e 85%"
        pc = movil
    else:
        movil = f"rgba({pino}, 0) 0%, rgba({pino}, 0) 40%, rgba({pino}, 0.88) 80%, #1a3f2e 100%"
        pc = f"rgba({pino}, 0) 0%, rgba({pino}, 0) 48%, rgba({pino}, 0.75) 76%, #1a3f2e 100%"
    for ext in FONDO_EXTENSIONES:
        if (STATIC_DIR / f"fondo.{ext}").is_file():
            url = f'url("/app/static/fondo.{ext}")'
            return (
                "<style>"
                '[data-testid="stApp"]::before {'
                ' content: ""; position: fixed; top: 0; left: 0; right: 0; height: 80vh;'
                " z-index: -1; pointer-events: none;"
                f" background: linear-gradient(to bottom, {movil}), {url} center top / cover no-repeat;"
                "}"
                "@media (min-width: 641px) {"
                '[data-testid="stApp"]::before {'
                " height: calc(56.25vw - 6vw);"
                f" background-image: linear-gradient(to bottom, {pc}), {url};"
                " background-size: 100% 100%, 100% auto;"
                " background-position: 0 0, center -6vw;"
                " background-repeat: no-repeat;"
                "}"
                "}"
                "</style>"
            )
    return ""


# Plantita de línea (solo contorno, sin relleno), en verde pino sobre el cuadrado ámbar.
_LOGO_SVG = (
    '<svg viewBox="0 0 24 24" fill="none" stroke="#1a3f2e" stroke-width="2.2" '
    'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
    '<path d="M12 20.5V12.5"/>'
    '<path d="M12 13c0-4 -2.6-6.2-6.8-6.2 0 4.2 2.7 6.2 6.8 6.2z"/>'
    '<path d="M12 11c0-3.4 2.3-5.4 6.2-5.4 0 3.5-2.3 5.4-6.2 5.4z"/>'
    "</svg>"
)


def brand_html(compact: bool = False) -> str:
    """Marca: logo ámbar y "AgroBot" con "Bot" en ámbar. `compact` la achica (chat en curso)."""
    clase = "brand compact" if compact else "brand"
    return (
        f'<div class="{clase}"><span class="brand-logo">{_LOGO_SVG}</span>'
        '<span class="brand-name">Agro<b>Bot</b></span></div>'
    )


def headline_html() -> str:
    """Espacio para que se vea la foto, y titular de la pantalla de inicio."""
    return '<div class="hero-spacer"></div><div class="headline">Del dato a la decisión</div>'

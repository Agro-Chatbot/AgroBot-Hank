import matplotlib

matplotlib.use("Agg")  # backend sin display, para servidor / tests
import math
import re
import textwrap

import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.ticker import FuncFormatter, MaxNLocator

# Etiquetas legibles en español para cada clave de AGGS, usadas en los títulos
# de los gráficos (el `summary` que vuelve al agente conversacional no usa
# este mapeo y no cambia).
AGG_LABELS = {"sum": "Suma", "mean": "Promedio", "count": "Cantidad"}

TITLE_FONTSIZE = 14
TITLE_FONTWEIGHT = "bold"


# Ortografía para mostrar: los nombres de columna y algunos valores de la base van sin tildes ni
# ñ (para no complicar el SQL), pero al usuario se le muestran bien escritos. Solo afecta lo que
# se dibuja; las consultas y el resumen que ve el agente no cambian.
_ORTOGRAFIA = {
    "Anio": "Año",
    "anio": "año",
    "Anios": "Años",
    "anios": "años",
    "Estacion": "Estación",
    "estacion": "estación",
    "Milimetros": "Milímetros",
    "milimetros": "milímetros",
    "Promocion": "Promoción",
    "promocion": "promoción",
    "Raigras": "Raigrás",
    "raigras": "raigrás",
    "Maiz": "Maíz",
    "maiz": "maíz",
}
_RE_ORTOGRAFIA = re.compile(
    r"\b(" + "|".join(sorted(_ORTOGRAFIA, key=len, reverse=True)) + r")\b"
)


def _bonito(texto):
    """Devuelve `texto` con la ortografía correcta para mostrar (ej. "Anio" -> "Año")."""
    return _RE_ORTOGRAFIA.sub(lambda m: _ORTOGRAFIA[m.group(0)], str(texto))


def _titulo(agg, y, x):
    """Título legible para gráficos agregados: 'Suma de X por Y' en vez de 'sum de X por Y'."""
    label = AGG_LABELS.get(agg, agg.capitalize())
    variable = y or "registros"
    return _bonito(f"{label} de {variable} por {x}")


# Paleta de gráficos: verdes de la presentación del proyecto, bien distintos entre sí (bosque,
# lima, verde azulado, verde vivo, salvia) y, si hacen falta más series, un celeste y un gris.
# El amarillo maíz (HIGHLIGHT_COLOR) no entra en el ciclo: se reserva para destacar (por
# ejemplo, la línea de referencia). Todos superan 3:1 de contraste contra fondo blanco
# (fórmula de luminancia relativa WCAG):
#   #1a3f2e 11.70  #6b9a2b 3.34  #1b7f79 4.82  #3c8d2f 4.16  #5e8f5c 3.78
#   #3a86b8  3.98  #7a8580 3.82  maíz #b87a0a 3.6
CHART_PALETTE = ["#1a3f2e", "#6b9a2b", "#1b7f79", "#3c8d2f", "#5e8f5c", "#3a86b8", "#7a8580"]
HIGHLIGHT_COLOR = "#b87a0a"
CREAM = "#f2ecdc"  # fondo de las figuras: menos áspero que el blanco puro


def _new_figure(figsize):
    """Crea (fig, ax) con fondo crema explícito y el ciclo de color propio (CHART_PALETTE)."""
    fig, ax = plt.subplots(figsize=figsize)
    fig.patch.set_facecolor(CREAM)
    ax.set_facecolor(CREAM)
    ax.set_prop_cycle(color=CHART_PALETTE)
    return fig, ax


# --- Acabado visual de los gráficos (limpio, con poco ruido) ---

BAR_COLOR = CHART_PALETTE[3]  # verde vivo: las barras de una sola serie van de un solo color
INK = "#1a3f2e"  # títulos y números destacados
MUTED = "#4c5b50"  # ejes y etiquetas
GRID = "#e1e6e2"
AXIS = "#c5cdc7"
TITLE_SIZE = 15


def colores_para(n):
    """Colores para `n` porciones: la paleta tal cual y, si hace falta más, tonos más claros
    de los mismos colores (para que una leyenda con muchas categorías siga siendo legible)."""
    if n <= len(CHART_PALETTE):
        return list(CHART_PALETTE)
    claros = []
    for color in CHART_PALETTE:
        r, g, b = (int(color[i:i + 2], 16) for i in (1, 3, 5))
        claros.append("#{:02x}{:02x}{:02x}".format(*(int(c + (255 - c) * 0.45) for c in (r, g, b))))
    return (list(CHART_PALETTE) + claros)[: max(n, len(CHART_PALETTE))]


def _fmt_es(valor):
    """Número legible en español: miles con punto, decimales con coma ("1.420,8")."""
    if valor is None or valor != valor:
        return ""
    if abs(valor) >= 1000:
        texto = f"{valor:,.0f}"
    elif abs(valor) >= 100:
        texto = f"{valor:,.1f}"
    else:
        texto = f"{valor:,.2f}"
    return texto.replace(",", "_").replace(".", ",").replace("_", ".")


def _fmt_tick(valor):
    """Marca del eje: entero con separador de miles si no tiene decimales."""
    if valor == int(valor):
        return f"{int(valor):,}".replace(",", ".")
    return _fmt_es(valor)


def _ylabel(agg, y):
    """Etiqueta del eje Y en lenguaje natural ("Promedio de X" en vez de "mean(X)")."""
    if agg == "count":
        return "Cantidad"
    return _bonito(f"{AGG_LABELS.get(agg, agg.capitalize())} de {y}")


def _pulir(ax):
    """Quita bordes innecesarios, suaviza grilla y ejes y alinea el título a la izquierda."""
    for lado in ("top", "right"):
        ax.spines[lado].set_visible(False)
    for lado in ("left", "bottom"):
        ax.spines[lado].set_color(AXIS)
    ax.grid(axis="y", color=GRID, linewidth=1)
    ax.grid(axis="x", visible=False)
    ax.set_axisbelow(True)
    ax.tick_params(colors=MUTED, labelsize=10, length=0)
    for etiqueta in (ax.xaxis.label, ax.yaxis.label):
        etiqueta.set_color(MUTED)
        etiqueta.set_size(10.5)
    ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: _fmt_tick(v)))
    ax.set_xlabel(_bonito(ax.get_xlabel()))
    ax.set_ylabel(_bonito(ax.get_ylabel()))
    formato = ax.xaxis.get_major_formatter()
    izq, der = sorted(ax.get_xlim())
    marcas = [m for m in ax.get_xticks() if izq <= m <= der]
    textos = [formato(m, i) for i, m in enumerate(marcas)]
    corregidos = [_bonito(t) for t in textos]
    if corregidos != textos:
        ax.set_xticks(marcas)
        ax.set_xticklabels(corregidos)
    texto_titulo = _bonito(ax.get_title())
    titulo = "\n".join(textwrap.wrap(texto_titulo, 60)) or texto_titulo
    ax.set_title(titulo, fontsize=TITLE_SIZE, fontweight="bold", color=INK, pad=16)
    ax.title.set_position((0, 1.0))
    ax.title.set_ha("left")
    leyenda = ax.get_legend()
    if leyenda is not None:
        leyenda.set_loc("upper left")
        leyenda.set_bbox_to_anchor((1.02, 1.0), transform=ax.transAxes)
        leyenda.set_frame_on(False)
        leyenda.get_title().set_color(INK)
        leyenda.get_title().set_text(_bonito(leyenda.get_title().get_text()))
        for texto in leyenda.get_texts():
            texto.set_text(_bonito(texto.get_text()))
            texto.set_color(MUTED)


def _colocar_leyenda(ax):
    """Ubica la leyenda sin achicar el gráfico: al costado si es corta y, si tiene muchas
    entradas o nombres largos, debajo del gráfico y repartida en columnas. En ese caso la
    figura se hace más alta (el área de dibujo conserva su tamaño) y `_ajustar` reserva el
    espacio de abajo."""
    leyenda = ax.get_legend()
    if leyenda is None:
        return
    nombres = [t.get_text() for t in leyenda.get_texts()]
    largo = max((len(n) for n in nombres), default=0)
    if len(nombres) <= 6 and largo <= 16:
        return
    fig = ax.figure
    handles = list(leyenda.legend_handles)
    titulo = leyenda.get_title().get_text()
    leyenda.remove()
    ancho, alto = fig.get_size_inches()
    columnas = max(1, min(len(nombres), int(ancho * 0.9 / (largo * 0.085 + 0.5))))
    filas = math.ceil(len(nombres) / columnas)
    extra = 0.3 * filas + (0.35 if titulo else 0.1)
    fig.set_size_inches(ancho, alto + extra)
    fig._rect_leyenda = (0, extra / (alto + extra), 1, 1)
    nueva = fig.legend(
        handles, nombres, loc="lower center", ncol=columnas, frameon=False,
        title=titulo or None, labelcolor=MUTED, fontsize=10,
    )
    if titulo:
        nueva.get_title().set_color(INK)


def _ajustar(fig):
    """`tight_layout` que respeta el espacio reservado para una leyenda inferior."""
    fig.tight_layout(rect=getattr(fig, "_rect_leyenda", (0, 0, 1, 1)))


def _pulir_barras(ax, etiquetas=True):
    """Acabado de gráficos de barras: etiquetas de valor y rotación solo si hace falta."""
    _pulir(ax)
    _ordenar_marcas_x(ax)
    total = sum(len(c) for c in ax.containers)
    if etiquetas and 0 < total <= 14:
        for contenedor in ax.containers:
            textos = ax.bar_label(
                contenedor,
                labels=[_fmt_es(b.get_height()) for b in contenedor],
                padding=3,
                fontsize=8.5 if len(ax.containers) > 1 else 9,
                color=INK,
            )
            # Fondo del color de la figura: la línea de referencia no atraviesa los números.
            for texto in textos:
                texto.set_bbox({"boxstyle": "round,pad=0.15", "fc": CREAM, "ec": "none", "alpha": 0.9})
        arriba = ax.get_ylim()[1]
        if arriba > 0:
            ax.set_ylim(top=arriba * 1.1)
    _colocar_leyenda(ax)


def _ordenar_marcas_x(ax):
    """Evita que las marcas del eje X se pisen: las inclina o deja una de cada tantas."""
    marcas = ax.get_xticklabels()
    n = len(marcas)
    largo = max((len(m.get_text()) for m in marcas), default=0)
    if n > 14:
        ax.tick_params(axis="x", labelrotation=60)
    elif n > 6 or largo > 10:
        ax.tick_params(axis="x", labelrotation=30)
    else:
        ax.tick_params(axis="x", labelrotation=0)
    if n > 6 or largo > 10:
        for marca in ax.get_xticklabels():
            marca.set_ha("right")
    salto = math.ceil(n / 16) if n > 16 else 1
    if salto > 1:
        for i, marca in enumerate(ax.get_xticklabels()):
            marca.set_visible(i % salto == 0)


def _marcas_de_indice(ax, indice):
    """Marcas del eje X de un gráfico de líneas, una por cada valor del índice.

    Con índice de texto, matplotlib reparte marcas intermedias y los nombres de los extremos
    pueden quedar sin dibujar (ej. dos años: solo aparece el primero). Con índice numérico
    entero, evita marcas decimales (2024,5). Un índice de fechas se deja como está."""
    if pd.api.types.is_datetime64_any_dtype(indice):
        return
    if pd.api.types.is_numeric_dtype(indice):
        ax.xaxis.set_major_locator(MaxNLocator(integer=True))
        return
    ax.set_xticks(range(len(indice)))
    ax.set_xticklabels([str(valor) for valor in indice])


def _pulir_lineas(ax):
    """Acabado de gráficos de líneas: trazo grueso y marcadores con borde de color crema."""
    _pulir(ax)
    _ordenar_marcas_x(ax)
    _colocar_leyenda(ax)
    for linea in ax.lines:
        if linea.get_linestyle() == "-":
            linea.set_linewidth(2.6)
            linea.set_markersize(7)
            linea.set_markeredgecolor(CREAM)
            linea.set_markeredgewidth(1.5)

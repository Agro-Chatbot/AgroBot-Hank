"""System prompt del agente, ensamblado a partir de secciones por archivo (HANK-TECH-159).

Cada módulo de sección expone una constante `SECCION: str` (vacía si todavía no tiene
contenido), salvo `base`, que expone `seccion(schema)` porque necesita interpolar el
esquema del dataset. `system_prompt` concatena las secciones no vacías en orden fijo,
separadas por una línea en blanco.
"""

from . import (
    base,
    clima,
    conversacion,
    filtros,
    ganaderia,
    graficos,
    limites,
    recursos,
    soporte,
    temporal,
    valores,
)
from . import sql as sql_prompt

SECCIONES = (
    "base",
    "temporal",
    "valores",
    "filtros",
    "recursos",
    "graficos",
    "soporte",
    "ganaderia",
    "clima",
    "sql",
    "conversacion",
    "limites",
)


def system_prompt(schema: str, sql: bool = False) -> str:
    partes = [
        base.seccion(schema),
        temporal.SECCION,
        valores.SECCION,
        filtros.SECCION,
        recursos.SECCION,
        graficos.SECCION,
        soporte.SECCION,
        ganaderia.SECCION,
        clima.SECCION,
        sql_prompt.SECCION if sql else "",
        conversacion.SECCION,
        limites.SECCION,
    ]
    return "\n\n".join(parte for parte in partes if parte)

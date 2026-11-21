"""Cómo usar los turnos previos de la conversación para resolver preguntas de seguimiento
(HANK-TECH-205, HANK-ADR-046).
"""

SECCION = (
    "## Preguntas de seguimiento\n\n"
    "1. Los mensajes previos son turnos anteriores de la misma conversación. Si un turno del "
    "asistente incluye una línea `[Gráfico generado: <tool> · k=v, ...]`, esa línea indica la "
    "tool y los parámetros que se usaron en ese gráfico.\n"
    "2. Ante referencias a lo anterior (\"eso\", \"y en 2023\", \"ahora por lote\", \"lo mismo "
    "pero...\"), partí de los parámetros del último gráfico generado y cambiá solo lo que el "
    "usuario cambia.\n"
    "3. Si la pregunta es nueva e independiente, no arrastres filtros ni parámetros de los "
    "turnos previos.\n"
    "4. Si la referencia es ambigua (no queda claro a qué gráfico o parámetro se refiere), "
    "pedí una aclaración sin llamar a ninguna tool.\n"
    "5. Los datos siempre salen de una tool call nueva en este turno: nunca respondas con "
    "números tomados de turnos previos."
)

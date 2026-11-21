---
domain: tech
type: decision
---

# HANK-ADR-051 — Estilo de gráficos verde/maíz sobre crema

## Estado

`Aceptada`

(El estado vive en `02-System/decisions.json`; acá se refleja para lectura.)

## Fecha

2026-11-21

## Contexto

HANK-ADR-022 fijó para los PNG de `charts` la paleta "minimalista" (`#111111`, rojo, verde, ámbar,
grises) sobre fondo blanco. El fork `danielkolod/AgroBot-Hank` tiene un estilo propio (verdes de la
presentación, maíz para destacar, fondo crema, valores sobre las barras, dona, ortografía correcta) que el
usuario eligió incorporar (HANK-PLAN-006, "UI nueva + estilo gráficos"). La UI Streamlit se ajusta aparte
(HANK-TECH-215).

## Opciones consideradas

### Opción A — Mantener la paleta minimalista de HANK-ADR-022

- Pros: sin trabajo; contraste ya verificado.
- Contras: los gráficos no combinan con la UI nueva; sin valores en barras ni dona.

### Opción B — Portar el estilo del fork

- Pros: coherencia visual con la UI y la presentación; gráficos más legibles para un usuario rural.
- Contras: más código de estilo en `charts/style.py` (helpers de pulido, formato numérico español).

## Decisión

Opción B. Paleta de 7 verdes/azul/gris (`CHART_PALETTE`), maíz `#b87a0a` (`HIGHLIGHT_COLOR`) reservado para
destacar (línea de referencia), fondo `CREAM` `#f2ecdc`, valores sobre barras, `pie_chart` como dona y
`_bonito` para mostrar ortografía correcta (Anio -> Año) solo en lo dibujado: ni los datos ni el `summary`
que vuelve al agente cambian. Todos los colores de la paleta superan 3:1 contra blanco.

## Consecuencias

- Positivas: PNG coherentes con la UI nueva; mejor lectura de valores y leyendas largas.
- Deuda / costo asumido: el contraste sobre crema no se revalidó color por color.
- Supersede solo en parte a HANK-ADR-022: lo que cambia es la paleta y el fondo de los gráficos; el
  resto del estilo minimalista (UI) sigue vigente, por eso HANK-ADR-022 permanece `Aceptada`.

## Relacionadas

- Supersede parcialmente: HANK-ADR-022. Relacionadas: HANK-TECH-212, HANK-TECH-215, HANK-PLAN-006.

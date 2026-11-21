---
domain: tech
type: decision
---

# HANK-ADR-047 — El LLM puede escribir SQL, solo SELECT, sobre un DuckDB aislado

## Estado

`Aceptada` — supersede a HANK-ADR-002.

(El estado vive en `02-System/decisions.json`; acá se refleja para lectura.)

## Fecha

2026-11-21

## Contexto

HANK-ADR-002 eligió tools de graficado predefinidas y prohibió ejecutar cualquier código generado
por el LLM. Con dos datasets (tasas y precipitaciones, HANK-ADR-044) aparecen preguntas que las tools no
cubren: cruzar lluvia con tasa por período, coeficiente de variación entre años, rankings o producción
acumulada. HANK-TECH-059 quedó `not_ready` esperando esta revisión.

El fork `danielkolod/AgroBot-Hank` (commits hasta `e5f5240`, noviembre de 2026) implementó un modo SQL
con DuckDB y un sandbox concreto, y lo probó con 57 preguntas reales. Sesión
`20261121-V08_analisis_fork_agrobot_sql`, plan HANK-PLAN-005.

## Opciones consideradas

### Opción A — Mantener HANK-ADR-002 (solo tools)

- Pros: máxima predecibilidad, sin superficie de ataque nueva.
- Contras: cada cálculo nuevo exige una tool nueva; los cruces entre datasets quedan sin respuesta.

### Opción B — SQL parametrizado (plantillas con parámetros validados)

- Pros: sin código libre.
- Contras: es otra forma de las tools predefinidas, con el mismo techo de cobertura.

### Opción C — SQL generado por el LLM, restringido a un único SELECT sobre un DuckDB aislado

- Pros: cubre cruces y agregaciones arbitrarias; el sandbox es chico y se puede testear; las tools de
  gráfico siguen siendo las únicas que dibujan.
- Contras: menos predecibilidad; errores de dominio en el SQL (sumar una tasa) que hay que frenar en
  código y en el prompt.

## Decisión

Opción C. El único código generado por el LLM que se ejecuta es **una sentencia SQL `SELECT` (o
`WITH ... SELECT`)**. Python, pandas y cualquier otro código generado siguen prohibidos. Gráficos: solo
las tools predefinidas, que pueden graficar el resultado del último SELECT.

Modelo de seguridad, obligatorio y cubierto por tests:

- DuckDB en memoria, cargado desde los DataFrames ya leídos (`tasas`, `precipitaciones`). Después de
  cargar: `SET enable_external_access = false` y `SET lock_configuration = true`.
- Se valida con `extract_statements`: exactamente una sentencia y de tipo `SELECT`. Cualquier otra cosa
  se rechaza con un error legible para el modelo.
- Resultado de hasta 20.000 filas; timeout de 15 s (`cursor.interrupt`).
- Barrera de dominio en código: se rechaza `SUM("Kg MS ha/día")`, con un mensaje que explica cómo
  corregirlo.

## Consecuencias

- Positivas: el agente responde preguntas de cruce lluvia/tasa y agregados sin tools nuevas.
- Deuda / costo asumido: dependencia `duckdb`; más pasos por pregunta (más tokens); hay que auditar
  la calidad del SQL con el golden set.
- Qué habilita o bloquea: habilita HANK-TECH-059/208/209. Cualquier ampliación (escritura, otros
  lenguajes, acceso a archivos) requiere una ADR nueva.

## Relacionadas

- Supersede: HANK-ADR-002.
- Relacionadas: HANK-ADR-044 (dos datasets), HANK-ADR-046 (multi-turno), HANK-TECH-059, HANK-TECH-208,
  HANK-TECH-209, HANK-PLAN-005.

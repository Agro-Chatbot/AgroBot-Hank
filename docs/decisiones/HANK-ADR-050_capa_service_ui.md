---
domain: tech
type: decision
---

# HANK-ADR-050 — Capa `service.py` entre la UI y la lógica de IA

## Estado

`Aceptada`

(El estado vive en `02-System/decisions.json`; acá se refleja para lectura.)

## Fecha

2026-11-21

## Contexto

`app.py` hoy carga los datos, arma el almacén, llama a `answer`, maneja las excepciones, serializa la
figura y guarda el historial: mezcla dibujo y lógica, y el rediseño de la UI del fork
(HANK-TECH-215) lo reescribe entero. El fork (commit `5893301`) separa esas responsabilidades con
`service.py`. Sesión 20261121-V17, HANK-PLAN-006.

## Opciones consideradas

### Opción A — Dejar la lógica en `app.py`

- Pros: un archivo menos.
- Contras: el rediseño toca lógica y dibujo a la vez; los errores y el PNG solo se prueban con AppTest.

### Opción B — `service.py` con `load_dataset()`, `ask()` y `Reply(kind, text, image_png)`

- Pros: la UI solo dibuja y se puede reemplazar; la lógica se testea sin Streamlit.
- Contras: una capa más (chica, sin abstracción genérica).

## Decisión

Opción B. `app.py` no importa `agent`, `charts` ni `matplotlib`.

## Consecuencias

- Positivas: el rediseño de la UI y los cambios del agente no se pisan; `ask()` concentra validación,
  errores amigables y PNG.
- Deuda / costo asumido: `Reply` tiene que transportar lo que pide el multi-turno (`tool_call`) para no
  romper HANK-ADR-046.

## Relacionadas

- Relacionada con: HANK-ADR-046, HANK-ADR-021, HANK-TECH-211, HANK-TECH-215, HANK-PLAN-006.

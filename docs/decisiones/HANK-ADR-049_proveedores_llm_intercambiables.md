---
domain: tech
type: decision
---

# HANK-ADR-049 — Proveedores de LLM intercambiables con un adaptador OpenAI-compatible

## Estado

`Aceptada` (supersede a HANK-ADR-004)

(El estado vive en `02-System/decisions.json`; acá se refleja para lectura.)

## Fecha

2026-11-21

## Contexto

HANK-ADR-004 acopló el agente al SDK de Anthropic y dejó la abstracción para cuando hubiera un caso
real. Ese caso apareció: el fork `danielkolod/AgroBot-Hank` (commit `46abb3e`) corre el chatbot con
planes gratuitos (Gemini, Groq, OpenRouter), y las corridas propias se cortaron dos veces por falta de
crédito (2026-09-15, 2026-10-28) y una por una key inválida (sesión 20261121-V15). El usuario pidió
incorporar los aportes del fork (sesión 20261121-V17, HANK-PLAN-006).

## Opciones consideradas

### Opción A — Mantener solo Anthropic (HANK-ADR-004)

- Pros: sin código nuevo, MLflow traza todo.
- Contras: sin alternativa cuando no hay crédito o key.

### Opción B — Adaptador que imita `client.messages.create` (el del fork)

- Pros: `agent.py` no cambia; cualquier servicio compatible con OpenAI (incluidos Ollama/LM Studio).
- Contras: hay que traducir tool use en los dos sentidos; el autolog de MLflow solo cubre Anthropic.

### Opción C — Librería multi-proveedor (LiteLLM u otra)

- Pros: mantiene otro la traducción.
- Contras: dependencia pesada y obliga a reescribir el agente a otra interfaz.

## Decisión

Opción B: `LLM_PROVIDER` en `.env` (default `anthropic`) y `llm_openai.OpenAICompatClient` para el
resto, con `openai` como extra opcional. Es la que menos toca el agente y ya está probada en el fork.

## Consecuencias

- Positivas: se puede correr el chatbot sin crédito de Anthropic; el default no cambia.
- Deuda / costo asumido: mantener la traducción de tool use; modelos chicos eligen peor las tools, así
  que la calidad de las respuestas depende del proveedor; las trazas de MLflow solo cubren Anthropic.
- Las rondas de evaluación oficiales siguen corriendo con Anthropic, porque comparar entre proveedores
  necesitaría otra decisión.

## Relacionadas

- Supersede: HANK-ADR-004. Relacionada con: HANK-ADR-048, HANK-TECH-213, HANK-PLAN-006.

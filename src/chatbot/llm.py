import os

import anthropic

from . import config

if config.MLFLOW_TRACKING_URI:
    import mlflow

    mlflow.set_tracking_uri(config.MLFLOW_TRACKING_URI)
    mlflow.set_experiment(config.MLFLOW_EXPERIMENT)
    if config.LLM_PROVIDER == "anthropic":
        mlflow.anthropic.autolog()
    else:
        # Gemini, Groq, OpenRouter y openai_compat van por el cliente de OpenAI (HANK-ADR-049).
        mlflow.openai.autolog()

_client = None


def get_client():
    """Cliente del proveedor configurado (`config.LLM_PROVIDER`), con la interfaz
    `client.messages.create` de Anthropic (el adaptador de OpenAI la imita)."""
    global _client
    if _client is not None:
        return _client

    provider = config.PROVIDERS.get(config.LLM_PROVIDER)
    if provider is None:
        raise RuntimeError(
            f"LLM_PROVIDER desconocido: '{config.LLM_PROVIDER}'. "
            f"Opciones: {', '.join(config.PROVIDERS)}."
        )
    key_env = provider["key_env"]
    api_key = config.ANTHROPIC_API_KEY if key_env == "ANTHROPIC_API_KEY" else os.getenv(key_env, "")
    if not api_key and config.LLM_PROVIDER != "openai_compat":
        raise RuntimeError(f"Falta {key_env} en el .env.")
    if not config.LLM_MODEL:
        raise RuntimeError("Falta LLM_MODEL en el .env para este proveedor.")

    if config.LLM_PROVIDER == "anthropic":
        _client = anthropic.Anthropic(api_key=api_key)
    else:
        if not provider["base_url"]:
            raise RuntimeError("Falta LLM_BASE_URL en el .env para LLM_PROVIDER=openai_compat.")
        from .llm_openai import OpenAICompatClient

        _client = OpenAICompatClient(api_key=api_key or "none", base_url=provider["base_url"])
    return _client

import anthropic

from . import config

if config.MLFLOW_TRACKING_URI:
    import mlflow

    mlflow.set_tracking_uri(config.MLFLOW_TRACKING_URI)
    mlflow.set_experiment(config.MLFLOW_EXPERIMENT)
    mlflow.anthropic.autolog()

_client: anthropic.Anthropic | None = None


def get_client() -> anthropic.Anthropic:
    global _client
    if _client is None:
        if not config.ANTHROPIC_API_KEY:
            raise RuntimeError("Falta ANTHROPIC_API_KEY en el .env.")
        _client = anthropic.Anthropic(api_key=config.ANTHROPIC_API_KEY)
    return _client

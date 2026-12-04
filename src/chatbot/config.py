import os
from pathlib import Path

from dotenv import load_dotenv

# .env en la raíz del proyecto (dos niveles arriba de src/chatbot/)
PROJECT_ROOT = Path(__file__).resolve().parents[2]
load_dotenv(PROJECT_ROOT / ".env")

ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")

# Proveedor de LLM (HANK-ADR-049). Los modelos gratuitos cambian seguido: se pisan con LLM_MODEL.
LLM_PROVIDER = os.getenv("LLM_PROVIDER", "anthropic").strip().lower()
PROVIDERS = {
    "anthropic": {"key_env": "ANTHROPIC_API_KEY", "base_url": None, "model": "claude-sonnet-4-6"},
    "gemini": {
        "key_env": "GEMINI_API_KEY",
        "base_url": "https://generativelanguage.googleapis.com/v1beta/openai/",
        "model": "gemini-3.5-flash-lite",
    },
    "groq": {
        "key_env": "GROQ_API_KEY",
        "base_url": "https://api.groq.com/openai/v1",
        "model": "llama-3.3-70b-versatile",
    },
    "openrouter": {
        "key_env": "OPENROUTER_API_KEY",
        "base_url": "https://openrouter.ai/api/v1",
        "model": "openrouter/free",
    },
    # Cualquier otro servicio compatible con OpenAI (Ollama, LM Studio, ...).
    "openai_compat": {
        "key_env": "LLM_API_KEY",
        "base_url": os.getenv("LLM_BASE_URL"),
        "model": "",
    },
}
_provider = PROVIDERS.get(LLM_PROVIDER)
LLM_MODEL = os.getenv("LLM_MODEL") or (_provider["model"] if _provider else "")

# Observabilidad (HANK-ADR-048): vacío = sin trazas, mlflow no se importa
MLFLOW_TRACKING_URI = os.getenv("MLFLOW_TRACKING_URI", "")
MLFLOW_EXPERIMENT = os.getenv("MLFLOW_EXPERIMENT", "Trace_AgroBot")

# `or`: una variable presente pero vacía en el .env también cae al default
_csv_path = os.getenv("CSV_PATH") or "data/sample.csv"
CSV_PATH = Path(_csv_path)
if not CSV_PATH.is_absolute():
    CSV_PATH = PROJECT_ROOT / CSV_PATH

_precip_csv_path = os.getenv("PRECIP_CSV_PATH") or "data/Campo_precipitaciones_2018-2026.csv"
PRECIP_CSV_PATH = Path(_precip_csv_path)
if not PRECIP_CSV_PATH.is_absolute():
    PRECIP_CSV_PATH = PROJECT_ROOT / PRECIP_CSV_PATH

OUTPUT_DIR = PROJECT_ROOT / "output"

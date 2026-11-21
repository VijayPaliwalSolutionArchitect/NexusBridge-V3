"""services.common.config — centralized, type-safe settings for NexusBridge V3.

Supports complete configuration across all 5 architectural bands:
  - Band 1: Ingress & Edge Gateway (.NET 8, Twilio HMAC, Media WebSocket)
  - Band 2: Voice & Telephony Runtime (STT/TTS, VAD)
  - Band 3: Intelligence & Integrations (FastAPI Core, FastMCP, AI Router, 5-Pool Budgets)
  - Band 4: Data & Persistence (PostgreSQL, pgvector, Qdrant, Redis)
  - Band 5: Web Workspace (Next.js 15)
  - Guardrails & Governance Policies
  - Evals & Observability
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Optional

# Root directory walk-up helper to find .env file
def _find_repo_root() -> Path:
    cur = Path(__file__).resolve().parent
    while cur != cur.parent:
        if (cur / ".env").exists() or (cur / ".git").exists() or (cur / "compose.yaml").exists():
            return cur
        cur = cur.parent
    return Path(__file__).resolve().parents[2]

REPO_ROOT = _find_repo_root()

def _load_env_file() -> None:
    """Lightweight stdlib .env parser (keeps code zero-dependency and fast)."""
    env_path = REPO_ROOT / ".env"
    if not env_path.exists():
        env_path = REPO_ROOT / ".env.example"
    if env_path.exists():
        try:
            with open(env_path, "r", encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if not line or line.startswith("#") or "=" not in line:
                        continue
                    k, v = line.split("=", 1)
                    k = k.strip()
                    v = v.strip().strip("'\"")
                    if k not in os.environ:
                        os.environ[k] = v
        except Exception:
            pass

_load_env_file()


@dataclass(frozen=True)
class Band1GatewayConfig:
    port: int = int(os.getenv("GATEWAY_PORT", "8085"))
    twilio_account_sid: str = os.getenv("TWILIO_ACCOUNT_SID", "AC_demo_simulation_account")
    twilio_auth_token: str = os.getenv("TWILIO_AUTH_TOKEN", "demo_auth_token_for_hmac")
    twilio_phone_number: str = os.getenv("TWILIO_PHONE_NUMBER", "+18005550199")
    media_stream_frame_size_ms: int = int(os.getenv("MEDIA_STREAM_FRAME_SIZE_MS", "20"))
    graph_webhook_secret: str = os.getenv("GRAPH_NOTIFICATION_SECRET", "nexus_graph_secret")
    dataverse_webhook_secret: str = os.getenv("DATAVERSE_WEBHOOK_SECRET", "nexus_dataverse_secret")


@dataclass(frozen=True)
class Band2VoiceConfig:
    port: int = int(os.getenv("VOICE_PORT", "8091"))
    deepgram_api_key: str = os.getenv("DEEPGRAM_API_KEY", "")
    elevenlabs_api_key: str = os.getenv("ELEVENLABS_API_KEY", "")
    cartesia_api_key: str = os.getenv("CARTESIA_API_KEY", "")
    vad_threshold: float = float(os.getenv("VAD_THRESHOLD", "0.5"))
    silence_timeout_ms: int = int(os.getenv("SPEECH_SILENCE_TIMEOUT_MS", "600"))


@dataclass(frozen=True)
class Band3IntelligenceConfig:
    api_port: int = int(os.getenv("PORT", "8000"))
    nexus_bridge_port: int = int(os.getenv("NEXUS_BRIDGE_PORT", "8090"))
    openai_api_key: str = os.getenv("OPENAI_API_KEY", "")
    anthropic_api_key: str = os.getenv("ANTHROPIC_API_KEY", "")
    groq_api_key: str = os.getenv("GROQ_API_KEY", "")
    gemini_api_key: str = os.getenv("GEMINI_API_KEY", "")
    ollama_base_url: str = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
    
    # 5-Pool Budget Router Caps & Thresholds
    monthly_budget_usd: float = float(os.getenv("SIM_MONTHLY_BUDGET_USD", "100.0"))
    soft_warning_threshold: float = float(os.getenv("BUDGET_WARNING_THRESHOLD", "0.80"))
    auto_approve_enabled: bool = os.getenv("AUTO_APPROVE_ENABLED", "false").lower() in ("true", "1", "yes")
    approval_expiry_hours: int = int(os.getenv("APPROVAL_EXPIRY_HOURS", "48"))


@dataclass(frozen=True)
class Band4DataConfig:
    database_url: str = os.getenv("DATABASE_URL", "")
    postgres_host: str = os.getenv("POSTGRES_HOST", "localhost")
    postgres_port: int = int(os.getenv("POSTGRES_PORT", "5432"))
    postgres_db: str = os.getenv("POSTGRES_DB", "nexusbridge")
    postgres_user: str = os.getenv("POSTGRES_USER", "nexusbridge")
    postgres_password: str = os.getenv("POSTGRES_PASSWORD", "change-me-strong-password")
    
    redis_url: str = os.getenv("REDIS_URL", "redis://localhost:6379/0")
    qdrant_url: str = os.getenv("QDRANT_URL", "http://localhost:6333")
    vector_backend: str = os.getenv("VECTOR_BACKEND", "pgvector")
    shared_embedder: str = os.getenv("SHARED_EMBEDDER", "BAAI/bge-m3")
    shared_reranker: str = os.getenv("SHARED_RERANKER", "BAAI/bge-reranker-v2-m3")
    embedding_dimension: int = int(os.getenv("EMBEDDING_DIM", "1024"))


@dataclass(frozen=True)
class Band5WebConfig:
    web_port: int = int(os.getenv("WEB_PORT", "3000"))
    api_base_url: str = os.getenv("NEXT_PUBLIC_API_BASE", "http://localhost:8000")
    simulate_mode: bool = os.getenv("SIMULATE", "1") == "1"


@dataclass(frozen=True)
class GuardrailsSettings:
    enabled: bool = os.getenv("GUARDRAILS_ENABLED", "true").lower() in ("true", "1", "yes")
    max_input_length: int = int(os.getenv("GUARDRAIL_MAX_INPUT_CHARS", "4000"))
    prompt_injection_strict: bool = os.getenv("GUARDRAIL_PROMPT_INJECTION_STRICT", "true").lower() in ("true", "1", "yes")
    pii_redaction_enabled: bool = os.getenv("GUARDRAIL_PII_REDACTION", "true").lower() in ("true", "1", "yes")
    deny_by_default_mutations: bool = os.getenv("GUARDRAIL_DENY_BY_DEFAULT", "true").lower() in ("true", "1", "yes")
    min_grounding_score: float = float(os.getenv("EVALS_STRICT_GROUNDING_THRESHOLD", "0.15"))


@dataclass(frozen=True)
class SystemConfig:
    simulate: bool = os.getenv("SIMULATE", "1") == "1"
    log_level: str = os.getenv("LOG_LEVEL", "INFO")
    app_env: str = os.getenv("APP_ENV", "development")
    secret_key: str = os.getenv("SECRET_KEY", "nexusbridge-v3-dev-secret-key-32chars")
    
    gateway: Band1GatewayConfig = field(default_factory=Band1GatewayConfig)
    voice: Band2VoiceConfig = field(default_factory=Band2VoiceConfig)
    intelligence: Band3IntelligenceConfig = field(default_factory=Band3IntelligenceConfig)
    data: Band4DataConfig = field(default_factory=Band4DataConfig)
    web: Band5WebConfig = field(default_factory=Band5WebConfig)
    guardrails: GuardrailsSettings = field(default_factory=GuardrailsSettings)


# Global singleton instance
settings = SystemConfig()

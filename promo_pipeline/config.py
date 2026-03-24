"""Central configuration — API keys and runtime settings."""
import os

# ── API Keys (set via environment variables) ──
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
SERPAPI_KEY = os.getenv("SERPAPI_KEY", "")
APOLLO_API_KEY = os.getenv("APOLLO_API_KEY", "")
BUILTWITH_KEY = os.getenv("BUILTWITH_KEY", "")
HUBSPOT_API_KEY = os.getenv("HUBSPOT_API_KEY", "")  # optional
LANGSMITH_API_KEY = os.getenv("LANGSMITH_API_KEY", "")
LANGSMITH_PROJECT = os.getenv("LANGSMITH_PROJECT", "promo-pipeline")
LANGSMITH_TRACING = os.getenv("LANGSMITH_TRACING", "false")

# ── Runtime Settings ──
LLM_MODEL = "gpt-4o-mini"          # low-reasoning model for prompts
LLM_TEMPERATURE = 0                 # deterministic outputs
LLM_MAX_TOKENS = 2048
LLM_TIMEOUT_SECONDS = 30

MAX_RETRIES = 3                     # per LLM call
BATCH_CONCURRENCY = 3               # max companies processed in parallel
CONTACT_CONCURRENCY = 3             # max contacts enriched in parallel
RATELIMIT_DELAY_SECONDS = 0.5       # delay between API calls

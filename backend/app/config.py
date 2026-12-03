import os

DB_PATH = os.environ.get("ASKDOCS_DB", "askdocs.db")
MAX_DOCS_PER_WORKSPACE = int(os.environ.get("ASKDOCS_MAX_DOCS", "6"))
MAX_UPLOAD_BYTES = int(os.environ.get("ASKDOCS_MAX_UPLOAD_MB", "5")) * 1024 * 1024
MAX_PAGES = int(os.environ.get("ASKDOCS_MAX_PAGES", "120"))
WORKSPACE_TTL_HOURS = int(os.environ.get("ASKDOCS_TTL_HOURS", "24"))
ASKS_PER_MINUTE = int(os.environ.get("ASKDOCS_ASKS_PER_MINUTE", "30"))
UPLOADS_PER_MINUTE = int(os.environ.get("ASKDOCS_UPLOADS_PER_MINUTE", "10"))

# Chunking
CHUNK_WORDS = 110
CHUNK_OVERLAP = 25

# Optional LLM (any OpenAI-compatible chat completions endpoint). Unset = fully local extractive mode.
LLM_API_KEY = os.environ.get("LLM_API_KEY", "")
LLM_BASE_URL = os.environ.get("LLM_BASE_URL", "https://api.openai.com/v1")
LLM_MODEL = os.environ.get("LLM_MODEL", "gpt-4o-mini")

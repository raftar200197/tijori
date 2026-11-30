from functools import lru_cache
from zoneinfo import ZoneInfo

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # App
    cors_origins: str = "http://localhost:3000"
    # Also allow origins matching this regex (e.g. Vercel preview URLs of the frontend).
    cors_origin_regex: str = ""
    public_base_url: str = "http://localhost:8000"
    demo_user_id: str = "demo"
    timezone: str = "Asia/Kolkata"
    max_upload_bytes: int = 5 * 1024 * 1024
    # Required header X-Admin-Key for /api/dev/*. Empty: dev endpoints work locally, refused on Vercel.
    admin_key: str = ""
    rate_limit_enabled: bool = True
    # Load the demo vault on startup when it is empty (used by docker compose).
    seed_on_startup: bool = False

    # MongoDB Atlas
    mongodb_uri: str = ""
    mongodb_db: str = "tijori"
    vector_index_name: str = "item_chunks_auto"
    embedding_model: str = "voyage-4"
    vector_search_enabled: bool = True

    # Cloudflare R2 (falls back to local disk when unset)
    r2_account_id: str = ""
    r2_access_key_id: str = ""
    r2_secret_access_key: str = ""
    r2_bucket: str = "tijori"
    local_storage_dir: str = "./data/files"

    # Gemini
    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.5-flash-lite"
    # Used when the main model is overloaded (503) or out of quota (429); separate quota bucket.
    gemini_fallback_model: str = "gemini-3.1-flash-lite"
    answer_with_llm: bool = False
    # "auto": rules first, Gemini only when rules find no type/date; "always"; "never"
    gemini_query_understanding: str = "auto"
    gemini_query_timeout: float = 4.0
    gemini_parse_timeout: float = 2.5

    # Sarvam
    sarvam_api_key: str = ""
    sarvam_stt_model: str = "saaras:v4"
    sarvam_stt_mode: str = "codemix"
    sarvam_tts_model: str = "bulbul:v4-flash"
    sarvam_tts_speaker: str = "shubh"  # fallback speaker, used with the bulbul:v3 fallback model
    # bulbul:v4-flash speaker per language. v4-flash has none for ml-IN / od-IN: those use bulbul:v3 + sarvam_tts_speaker.
    sarvam_tts_speakers: dict[str, str] = {
        "en-IN": "shubh_en_narration",
        "hi-IN": "kabir_hi_conversational",
        "bn-IN": "roopa_bn_conversational",
        "ta-IN": "gokul_ta_narration",
        "te-IN": "kavitha_te_conversation",
        "kn-IN": "chaitra_kn_conversation",
        "mr-IN": "nilesh_mr_conversation",
        "gu-IN": "pooja_gu_conversational",
        "pa-IN": "anand_pa_conversation",
    }

    # Worker
    worker_enabled: bool = True
    worker_poll_seconds: float = 2.0
    worker_max_attempts: int = 3
    # "loop": background task in the API process (local, Render).
    # "inline": process on save and on status polls (serverless, e.g. Vercel). Auto-detected on Vercel.
    worker_mode: str = ""
    # Vercel sets VERCEL=1 in its runtime.
    vercel: str = ""

    @property
    def inline_worker(self) -> bool:
        return self.worker_mode == "inline" or (not self.worker_mode and self.vercel == "1")

    @property
    def tz(self) -> ZoneInfo:
        return ZoneInfo(self.timezone)

    @property
    def r2_enabled(self) -> bool:
        return bool(self.r2_account_id and self.r2_access_key_id and self.r2_secret_access_key)

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()

from pydantic_settings import BaseSettings
from typing import Optional


class Settings(BaseSettings):
    app_name: str = "AikraCore"
    app_version: str = "0.1.0"
    debug: bool = True
    environment: str = "development"
    host: str = "0.0.0.0"
    port: int = 8000
    workers: int = 1
    secret_key: str = "change-me-in-production"
    api_key_header: str = "X-API-Key"
    allowed_api_keys: str = "key1,key2,key3"
    database_url: str = "sqlite:///./aikra.db"
    openrouter_api_key: Optional[str] = None
    openrouter_model: str = "mistralai/mistral-7b-instruct:free"
    default_llm_provider: str = "openrouter"
    openai_api_key: Optional[str] = None
    openai_model: str = "gpt-4o-mini"
    whatsapp_api_base_url: str = "http://129.159.224.220"
    supabase_url: Optional[str] = "https://hktpgjruwowdndcnrutx.supabase.co"
    supabase_key: Optional[str] = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6ImhrdHBnanJ1d293ZG5kY25ydXR4Iiwicm9sZSI6ImFub24iLCJpYXQiOjE3NzE5NTg2NzcsImV4cCI6MjA4NzUzNDY3N30.OiDatNSHT2edu80ufYd_KcG-XPYdhK_lJtuYOonoJE4"
    whatsapp_api_key: Optional[str] = None
    booking_api_url: Optional[str] = None
    booking_api_key: Optional[str] = None
    memory_max_history: int = 20
    rate_limit_per_minute: int = 15
    log_level: str = "INFO"
    log_file: str = "logs/aikra.log"

    @property
    def api_keys(self):
        return [k.strip() for k in self.allowed_api_keys.split(",") if k.strip()]

    class Config:
        env_file = ".env"
        case_sensitive = False


settings = Settings()

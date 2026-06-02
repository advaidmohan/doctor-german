from pathlib import Path

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

_BACKEND_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    """
    Configuration is read only from backend/.env (variables prefixed DOCTOR_GERMAN_).
    Copy .env.example → .env and edit there — do not change defaults in this file.
    """

    model_config = SettingsConfigDict(
        env_file=str(_BACKEND_ROOT / ".env"),
        env_file_encoding="utf-8",
        env_prefix="DOCTOR_GERMAN_",
        extra="ignore",
    )

    # Server
    host: str
    port: int
    reload: bool
    log_level: str

    # URLs / CORS
    frontend_url: str
    public_api_url: str
    cors_origins: str
    cors_allow_all: bool

    # Optional URL base path when reverse-proxied (e.g. /drgerman)
    base_path: str = ""

    # Paths (relative → resolved under backend/)
    cache_dir: Path
    data_dir: Path

    # PostgreSQL
    database_url: str
    database_maintenance_name: str

    # Auth
    jwt_secret: str
    jwt_algorithm: str
    jwt_expire_minutes: int

    # Admin seed (first boot)
    admin_email: str
    admin_username: str
    admin_password: str

    # Whisper / STT
    whisper_model: str
    whisper_device: str
    preload_whisper: bool
    whisper_beam_size: int
    whisper_best_of: int
    whisper_use_expected_prompt: bool
    whisper_use_language_prompt: bool
    whisper_prompt_max_chars: int
    whisper_low_confidence_retry: bool
    whisper_low_confidence_threshold: float
    whisper_retry_high_beam: bool
    whisper_temperatures: str
    audio_enhance_for_stt: bool
    max_upload_bytes: int
    rate_limit_per_minute: int

    # TTS
    piper_binary: str
    piper_model_path: Path

    @field_validator("cache_dir", "data_dir", "piper_model_path", mode="before")
    @classmethod
    def resolve_path(cls, v: str | Path) -> Path:
        p = Path(v)
        return p if p.is_absolute() else _BACKEND_ROOT / p

    @property
    def whisper_temperature_list(self) -> list[float]:
        return [float(x.strip()) for x in self.whisper_temperatures.split(",") if x.strip()]

    @property
    def cors_origin_list(self) -> list[str]:
        if self.cors_allow_all:
            return ["*"]
        if self.cors_origins.strip():
            return [o.strip() for o in self.cors_origins.split(",") if o.strip()]
        if self.frontend_url.strip():
            return [self.frontend_url.rstrip("/")]
        return []

    @field_validator("base_path", mode="before")
    @classmethod
    def normalize_base_path(cls, v: str | None) -> str:
        if v is None:
            return ""
        s = str(v).strip()
        if not s or s == "/":
            return ""
        if not s.startswith("/"):
            s = "/" + s
        return s.rstrip("/")


settings = Settings()
settings.cache_dir.mkdir(parents=True, exist_ok=True)

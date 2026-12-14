"""All settings come from environment variables (see .env.example)."""
import os
from functools import lru_cache


def _env(name: str, default: str = "") -> str:
    return os.environ.get(name, default).strip()


class Settings:
    def __init__(self) -> None:
        self.app_env = _env("APP_ENV", "development")  # development | production
        self.database_url = _env("DATABASE_URL", "sqlite:///./dev.db")
        self.secret_key = _env("SECRET_KEY", "dev-only-change-me")
        self.token_days = int(_env("TOKEN_DAYS", "30"))
        # Comma-separated list of allowed browser origins (the app and the admin dashboard)
        self.cors_origins = [o.strip() for o in _env(
            "CORS_ORIGINS", "http://localhost:5173,http://localhost:5174").split(",") if o.strip()]
        self.public_api_url = _env("PUBLIC_API_URL", "http://localhost:8000").rstrip("/")
        self.upload_dir = _env("UPLOAD_DIR", "./uploads")
        self.timezone = "Africa/Nairobi"

        # Pricing rules
        self.delivery_fee = int(_env("DELIVERY_FEE", "200"))
        self.free_delivery_over = int(_env("FREE_DELIVERY_OVER", "1500"))
        self.slot_capacity = int(_env("SLOT_CAPACITY", "12"))
        self.max_km_from_area = float(_env("MAX_KM_FROM_AREA", "10"))

        # M-Pesa (Daraja). MPESA_ENV: simulate | sandbox | production
        self.mpesa_env = _env("MPESA_ENV", "simulate")
        self.mpesa_type = _env("MPESA_TYPE", "till")  # till | paybill
        self.mpesa_consumer_key = _env("MPESA_CONSUMER_KEY")
        self.mpesa_consumer_secret = _env("MPESA_CONSUMER_SECRET")
        self.mpesa_shortcode = _env("MPESA_SHORTCODE")  # paybill number, or the till's store (head office) number
        self.mpesa_till = _env("MPESA_TILL")  # till number (PartyB) when MPESA_TYPE=till
        self.mpesa_passkey = _env("MPESA_PASSKEY")
        self.mpesa_callback_token = _env("MPESA_CALLBACK_TOKEN", "dev-callback-token")

        # AI insights (Anthropic). Without a key the dashboard shows rule-based summaries.
        self.anthropic_api_key = _env("ANTHROPIC_API_KEY")
        self.ai_model = _env("AI_MODEL", "claude-sonnet-5-5")

    @property
    def is_production(self) -> bool:
        return self.app_env == "production"

    def check(self) -> None:
        """Refuse to start in production with unsafe settings."""
        if not self.is_production:
            return
        problems = []
        if self.secret_key in ("", "dev-only-change-me") or len(self.secret_key) < 32:
            problems.append("SECRET_KEY must be set to a random value of 32+ characters")
        if self.mpesa_env == "simulate":
            problems.append("MPESA_ENV=simulate is not allowed in production")
        if self.mpesa_callback_token in ("", "dev-callback-token") or len(self.mpesa_callback_token) < 24:
            problems.append("MPESA_CALLBACK_TOKEN must be a random value of 24+ characters")
        if self.database_url.startswith("sqlite"):
            problems.append("DATABASE_URL must point at Postgres")
        if problems:
            raise RuntimeError("Unsafe production settings: " + "; ".join(problems))


@lru_cache
def get_settings() -> Settings:
    return Settings()

from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import ConfigDict, field_validator
from typing import Optional, List

_BACKEND_DIR = Path(__file__).resolve().parent.parent.parent
_ENV_FILE = _BACKEND_DIR / ".env"

class Settings(BaseSettings):
    """
    Application configuration settings.
    Reads from environment variables or .env file automatically.
    """
    PROJECT_NAME: str = "EducationOS - AI-Powered Education SaaS"
    ENVIRONMENT: str = "development"
    API_V1_STR: str = "/api/v1"
    
    # Database Configurations
    DATABASE_URL: str
    # ALEMBIC_DATABASE_URL: str
    AUTO_CREATE_TABLES: bool = False
    
    # JWT Configs
    SECRET_KEY: str
    JWT_SECRET_KEY: Optional[str] = None
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 # 60 Minutes
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7 # 7 Days

    # CORS Allowed Origins
    CORS_ORIGINS: List[str] = [
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "https://schoolos.app",
        "https://www.schoolos.app",
        "https://school-os.vercel.app",
        "https://educationosbd.com",
        "https://www.educationosbd.com",
        "https://educationos.vercel.app",
        "https://educationosai.vercel.app",
    ]
    CORS_ORIGIN_REGEX: Optional[str] = r"^https://([a-zA-Z0-9_-]+\.)?(vercel\.app|schoolos\.app|educationosbd\.com)$"

    # Core API Keys
    GEMINI_API_KEY: Optional[str] = None
    GOOGLE_API_KEY: Optional[str] = None
    GROQ_API_KEY: Optional[str] = None
    OPENROUTER_API_KEY: Optional[str] = None

    # Object Storage Configurations
    STORAGE_BACKEND: str = "local"
    STORAGE_BUCKET: str = "educationos-assets"
    STORAGE_BUCKET_NAME: str = "educationos-assets"
    STORAGE_ENDPOINT_URL: Optional[str] = None
    STORAGE_ACCESS_KEY_ID: Optional[str] = None
    STORAGE_SECRET_ACCESS_KEY: Optional[str] = None
    STORAGE_REGION: str = "auto"
    STORAGE_LOCAL_PATH: str = "uploads"

    # Communication Configurations
    EMAIL_PROVIDER: str = "mock"
    RESEND_API_KEY: Optional[str] = None
    RESEND_FROM_SECURITY: str = "EducationOS Security <security@educationosbd.com>"
    RESEND_FROM_BILLING: str = "EducationOS Billing <billing@educationosbd.com>"
    RESEND_FROM_NOREPLY: str = "EducationOS <noreply@educationosbd.com>"
    RESEND_FROM_OFFERS: str = "EducationOS Offers <offers@educationosbd.com>"
    RESEND_WEBHOOK_SECRET: Optional[str] = None
    RESEND_TOPIC_OFFERS_ID: str = "0c0c35df-f976-4b17-b3ff-0f13138fcd83"
    RESEND_USE_PUBLISHED_TEMPLATES: bool = True
    RESEND_TEMPLATE_HTML_FALLBACK: bool = True
    APP_PUBLIC_URL: str = "https://www.educationosbd.com"
    SUPABASE_AUTH_MANAGED_EMAILS: Optional[bool] = None
    BREVO_API_KEY: Optional[str] = None
    SMTP_HOST: Optional[str] = None
    SMTP_PORT: int = 587
    SMTP_USER: Optional[str] = None
    SMTP_PASSWORD: Optional[str] = None
    SMTP_FROM_EMAIL: Optional[str] = None
    SMS_GATEWAY_PROVIDER: str = "mock"
    GREENWEB_API_KEY: Optional[str] = None
    OSEL_API_KEY: Optional[str] = None
    SMS_API_KEY: Optional[str] = None

    PAYMENT_WEBHOOK_SECRET: Optional[str] = None      # python -c "import secrets; print(secrets.token_hex(32))"
    PAYMENT_CHECKOUT_BASE_URL: Optional[str] = None

    @field_validator("CORS_ORIGINS", mode="before")
    @classmethod
    def parse_cors_origins(cls, v: object) -> object:
        if isinstance(v, str):
            s = v.strip()
            if s.startswith("[") and s.endswith("]"):
                import json
                try:
                    return json.loads(s)
                except Exception:
                    pass
            return [x.strip() for x in s.split(",") if x.strip()]
        return v

    @field_validator("DATABASE_URL")
    @classmethod
    def normalize_db_url(cls, v: str) -> str:
        if not v:
            return v
        s = v.strip()
        if s.startswith("postgresql+psycopg://"):
            return "postgresql+psycopg2://" + s[len("postgresql+psycopg://"):]
        if s.startswith("postgres://"):
            return "postgresql+psycopg2://" + s[len("postgres://"):]
        if s.startswith("postgresql://") and not s.startswith("postgresql+"):
            return "postgresql+psycopg2://" + s[len("postgresql://"):]
        return s

    @field_validator("SECRET_KEY")
    @classmethod
    def enforce_strong_secret(cls, v: str) -> str:
        if len(v) < 32 or "educationos_secret_key_2026" in v:
            raise ValueError(
                "CRITICAL SECURITY FAILURE: SECRET_KEY must be a cryptographically random string of at least 32 characters."
            )
        return v

    @property
    def supabase_owns_auth_emails(self) -> bool:
        """
        Supabase Auth owns password recovery, email verification, OTP/magic links,
        and email change emails in production unless explicitly overridden.
        """
        if self.SUPABASE_AUTH_MANAGED_EMAILS is not None:
            return bool(self.SUPABASE_AUTH_MANAGED_EMAILS)
        return (self.ENVIRONMENT or "").strip().lower() == "production"

    # Pydantic v2 configuration:
    model_config = SettingsConfigDict(
        env_file=(str(_ENV_FILE), ".env"),
        case_sensitive=True,
        extra="ignore"
    )

# Instantiate the settings so it can be imported across the app
settings = Settings()
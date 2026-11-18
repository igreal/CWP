"""Configuración CWP10 — todo por env vars."""
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    DATABASE_URL: str = "postgresql+psycopg://cwp:cwp@postgres:5432/cwp10"
    JWT_SECRET: str = "change-me-in-production"
    JWT_ALG: str = "HS256"
    JWT_EXPIRE_MIN: int = 8 * 60

    # Vault (RF-VAULT): local-fernet | hashicorp-vault | azure-keyvault | aws-kms
    VAULT_PROVIDER: str = "local-fernet"
    VAULT_ADDR: str = "http://vault:8200"
    VAULT_TOKEN: str = "dev-root-token"
    CWP_SECRETS_KEY: str = ""  # KEK para local-fernet (32+ chars recomendado)

    # OpenTelemetry (RF-OTEL)
    OTEL_ENABLED: bool = False
    OTEL_SERVICE_NAME: str = "cwp10-backend"
    OTEL_EXPORTER_OTLP_ENDPOINT: str = "http://otel-collector:4318"

    ENVIRONMENT: str = "development"

    class Config:
        env_file = ".env"


settings = Settings()

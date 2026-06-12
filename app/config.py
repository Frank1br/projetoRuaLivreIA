from pydantic_settings import BaseSettings
from functools import lru_cache
from typing import Optional
from dotenv import load_dotenv

# Carrega o .env em os.environ. O pydantic-settings lê o .env só para os
# campos da classe Settings; variáveis extras (ex.: SMTP_*) não chegariam
# a os.getenv() sem isto. Como config.py é importado cedo, vale para todo
# código que use os.getenv().
load_dotenv()


class Settings(BaseSettings):
    database_url: str
    secret_key: str
    algorithm: str
    access_token_expire_minutes: int
    model_path: str
    confidence_threshold: float
    app_name: str
    debug: bool
    google_elevation_api_key: Optional[str] = None

    # Câmeras públicas da Prefeitura de Praia Grande (snapshots JPEG via polling)
    pg_cameras_api_url: str = "https://cameras.praiagrande.sp.gov.br/aovivo/api"
    pg_snapshot_url_base: str = "https://cameras.praiagrande.sp.gov.br/aovivo/get-snapshot/slideshow/"

    # Worker de ingestão (opt-in): roda o YOLO sobre os snapshots periodicamente
    camera_ingest_enabled: bool = False
    camera_poll_interval_seconds: int = 60

    class Config:
        env_file = ".env"
        # Ignora variáveis do .env que não são campos desta classe
        # (ex.: SMTP_*, lidas via os.getenv no email_service).
        extra = "ignore"


@lru_cache()
def get_settings():
    return Settings()
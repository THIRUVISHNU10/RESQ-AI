from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


BASE_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    APP_NAME: str = "RESQ-AI Backend"
    APP_VERSION: str = "1.0.0"
    DATABASE_URL: str = f"sqlite:///{(BASE_DIR / 'resq_ai.db').as_posix()}"
    UPLOAD_DIR: Path = BASE_DIR / "uploads"
    OUTPUT_DIR: Path = BASE_DIR / "outputs"
    MODEL_DIR: Path = BASE_DIR / "models"
    MODEL_NAME: str = "yolov8n.pt"
    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173,http://localhost:4173,*"
    MAX_UPLOAD_MB: int = 50
    DEFAULT_CONF_THRESHOLD: float = 0.25
    DEFAULT_FRAME_STRIDE: int = 5
    GEO_TARGET_ERROR_M: float = 10.0


settings = Settings()
settings.UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
settings.OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
settings.MODEL_DIR.mkdir(parents=True, exist_ok=True)

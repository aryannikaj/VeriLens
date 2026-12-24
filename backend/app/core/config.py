from pathlib import Path
from typing import Literal

from pydantic import Field, PositiveInt, SecretStr, field_validator, model_validator
from sqlalchemy.engine import make_url
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ROOT / ".env", extra="ignore", str_min_length=1, hide_input_in_errors=True)
    database_url: SecretStr
    test_database_url: SecretStr | None = None
    jwt_secret_key: SecretStr
    jwt_algorithm: Literal["HS256"] = "HS256"
    access_token_expire_minutes: PositiveInt = 60
    jwt_issuer: str = "verilens-api"
    jwt_audience: str = "verilens-frontend"

    @field_validator("database_url","test_database_url")
    @classmethod
    def validate_url(cls, value: SecretStr | None) -> SecretStr | None:
        if value is not None:
            try:
                url = make_url(value.get_secret_value())
            except Exception:
                raise ValueError("Invalid database configuration") from None
            if (url.drivername != "postgresql+psycopg" or not url.database
                    or not url.username or url.username == "postgres" or not url.host
                    or not url.password or url.password == "YOUR_PASSWORD"):
                raise ValueError("Use a dedicated PostgreSQL login")
        return value

    @field_validator("jwt_secret_key")
    @classmethod
    def validate_key(cls, value: SecretStr) -> SecretStr:
        key = value.get_secret_value()
        if len(key) < 32 or len(set(key)) < 12 or "REPLACE_WITH" in key.upper():
            raise ValueError("Generate a random JWT secret")
        return value
    app_name: str = "VeriLens AI API"
    app_version: str = "1.0.0"
    app_env: str = "development"
    debug: bool = False
    host: str = "127.0.0.1"
    port: int = Field(8000, ge=1, le=65535)
    api_prefix: str = Field("/api/v1", pattern=r"^(/[a-zA-Z0-9_-]+)+$")
    allowed_origins: list[str] = ["http://localhost:5173", "http://127.0.0.1:5173"]
    upload_directory: Path = Path("temp_uploads")
    max_image_size_mb: PositiveInt = 10
    image_model_general_path: Path = Path("model_weights/image/general")
    image_model_facial_path: Path = Path("model_weights/image/facial")
    model_device: Literal["cpu", "auto", "cuda"] = "cpu"
    model_offline_mode: bool = True
    max_image_pixels: PositiveInt = 20_000_000
    image_max_concurrent_inferences: PositiveInt = 1
    image_face_padding: float = Field(.2, ge=0, le=1)
    image_min_face_pixels: PositiveInt = 48
    image_score_low_threshold: float = .20
    image_score_high_threshold: float = .80
    facial_score_low_threshold: float = .20
    facial_score_high_threshold: float = .80

    def thresholds(self, mode: str) -> tuple[float, float]:
        if mode == "general":
            return self.image_score_low_threshold, self.image_score_high_threshold
        return self.facial_score_low_threshold, self.facial_score_high_threshold

    @model_validator(mode="after")
    def validate_thresholds(self):
        for mode in ("general", "facial"):
            low, high = self.thresholds(mode)
            if not 0 <= low < high <= 1:
                raise ValueError("Expected 0 <= low < high <= 1")
        low, high = self.video_score_low_threshold, self.video_score_high_threshold
        if (low, high) != (None, None) and (low is None or high is None or not 0 <= low < high <= 1):
            raise ValueError("Configure both video thresholds with 0 <= low < high <= 1")
        return self

    ffmpeg_dir: Path | None = None
    video_max_frames: PositiveInt = Field(10, le=10)
    video_score_low_threshold: float | None = None
    video_score_high_threshold: float | None = None
    max_video_size_mb: PositiveInt = Field(50, le=50)
    max_audio_size_mb: PositiveInt = Field(10, le=10)
    tesseract_cmd: str | None = None
    max_document_size_mb: PositiveInt = Field(20, le=20)
    max_screenshot_size_mb: PositiveInt = Field(10, le=10)
    max_video_duration_seconds: PositiveInt = Field(20, le=20)
    max_audio_duration_seconds: PositiveInt = Field(30, le=30)
    max_document_pages: PositiveInt = Field(10, le=10)
    max_text_words: PositiveInt = Field(5000, le=5000)
    max_text_characters: PositiveInt = Field(50000, le=50000)
    log_level: Literal["DEBUG","INFO","WARNING","ERROR"] = "INFO"

    @field_validator("allowed_origins")
    @classmethod
    def origins(cls, values: list[str]) -> list[str]:
        from urllib.parse import urlsplit
        for value in values:
            url = urlsplit(value)
            if (url.scheme not in {"http","https"} or not url.hostname or "*" in value
                    or url.username or url.path or url.query or url.fragment or url.port == 0):
                raise ValueError("Expected explicit HTTP origins")
        return values

    @field_validator("upload_directory", "image_model_general_path", "image_model_facial_path")
    @classmethod
    def directory(cls, path: Path) -> Path:
        return (ROOT / path).resolve()


settings = Settings()

from functools import lru_cache
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    telegram_bot_token: str = Field(default="", alias="TELEGRAM_BOT_TOKEN")
    telegram_admin_user_id: int = Field(default=0, alias="TELEGRAM_ADMIN_USER_ID")

    database_url: str = Field(default="sqlite+aiosqlite:////app/data/app.db", alias="DATABASE_URL")
    temp_dir: str = Field(default="/app/data/temp", alias="TEMP_DIR")

    whisper_model: str = Field(default="small", alias="WHISPER_MODEL")
    whisper_device: str = Field(default="cpu", alias="WHISPER_DEVICE")
    whisper_compute_type: str = Field(default="int8", alias="WHISPER_COMPUTE_TYPE")
    whisper_language: str = Field(default="it", alias="WHISPER_LANGUAGE")
    whisper_beam_size: int = Field(default=5, alias="WHISPER_BEAM_SIZE")
    whisper_vad_filter: bool = Field(default=True, alias="WHISPER_VAD_FILTER")
    whisper_model_dir: str = Field(default="/app/models", alias="WHISPER_MODEL_DIR")

    max_file_size_mb: int = Field(default=100, alias="MAX_FILE_SIZE_MB")
    max_audio_duration_minutes: int = Field(default=60, alias="MAX_AUDIO_DURATION_MINUTES")
    max_concurrent_transcriptions: int = Field(default=1, alias="MAX_CONCURRENT_TRANSCRIPTIONS")
    default_daily_audio_minutes: int = Field(default=120, alias="DEFAULT_DAILY_AUDIO_MINUTES")
    default_daily_files_limit: int = Field(default=30, alias="DEFAULT_DAILY_FILES_LIMIT")

    ffprobe_timeout_seconds: int = Field(default=60, alias="FFPROBE_TIMEOUT_SECONDS")
    ffmpeg_timeout_seconds: int = Field(default=300, alias="FFMPEG_TIMEOUT_SECONDS")
    transcription_timeout_seconds: int = Field(default=3600, alias="TRANSCRIPTION_TIMEOUT_SECONDS")
    telegram_download_timeout_seconds: int = Field(default=300, alias="TELEGRAM_DOWNLOAD_TIMEOUT_SECONDS")

    ai_enabled: bool = Field(default=False, alias="AI_ENABLED")
    ai_base_url: str = Field(default="http://cli-proxy-api:8317", alias="AI_BASE_URL")
    ai_api_key: str = Field(default="", alias="AI_API_KEY")
    ai_model: str = Field(default="claude-sonnet-4-5-20250929", alias="AI_MODEL")
    ai_timeout_seconds: int = Field(default=120, alias="AI_TIMEOUT_SECONDS")

    log_level: str = Field(default="INFO", alias="LOG_LEVEL")

    @property
    def max_file_size_bytes(self) -> int:
        return self.max_file_size_mb * 1024 * 1024

    @property
    def max_audio_duration_seconds(self) -> int:
        return self.max_audio_duration_minutes * 60


@lru_cache
def get_settings() -> Settings:
    return Settings()

import os
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    # Database
    database_url: str = "postgresql+asyncpg://nextcontact:your_password@localhost:5432/nextcontact"
    
    # External APIs
    whisperx_api_url: str = "http://127.0.0.1:7700/transcribe"
    llm_api_url: str = "http://127.0 .0.1:7870/api/v1/generate"
    
    # Application
    app_name: str = "NextContact"
    debug: bool = False
    log_level: str = "INFO"
    
    # File storage
    upload_dir: str = "uploads"
    temp_dir: str = "temp"
    
    class Config:
        env_file = ".env"


settings = Settings()
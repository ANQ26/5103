from pydantic_settings import BaseSettings
from typing import Optional
import os
from pathlib import Path

class Settings(BaseSettings):
    PROJECT_NAME: str = "NeuroAestheticsTherapy"
    VERSION: str = "1.0.0"
    API_V1_STR: str = "/api/v1"
    
    BACKEND_CORS_ORIGINS: list = ["http://localhost:3000", "http://localhost:5173"]
    
    DATA_SAMPLING_RATE_HZ: int = 50
    HRV_WINDOW_SIZE: int = 50
    EEG_CHANNELS: int = 8
    
    EMOTION_UPDATE_INTERVAL_MS: int = 500
    FEEDBACK_CONTROL_INTERVAL_MS: int = 1000
    
    class Config:
        case_sensitive = True
        env_file = ".env"

settings = Settings()

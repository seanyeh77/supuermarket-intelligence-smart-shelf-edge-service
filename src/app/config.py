"""
Configuration module for Edge Service
Supports both REAL and VIRTUAL sensor modes via environment variables
"""

import os
from enum import Enum
from typing import Optional
from pydantic_settings import BaseSettings, SettingsConfigDict


class SensorMode(str, Enum):
    """Sensor operation mode"""

    REAL = "REAL"
    VIRTUAL = "VIRTUAL"


class Settings(BaseSettings):
    """Application settings loaded from environment variables"""

    model_config = SettingsConfigDict(
        env_file=os.getenv("ENV_FILE", ".env"),
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",  # Ignore extra fields from .env
    )

    # Sensor Configuration
    sensor_mode: SensorMode = SensorMode.VIRTUAL
    sensor_read_interval: float = 0.333  # 3Hz (333ms)

    # Redis Configuration
    redis_host: str = "localhost"
    redis_port: int = 6379
    redis_db: int = 0
    redis_password: Optional[str] = None
    redis_key_prefix: str = "edge:"

    # Distance Sensor Configuration (for real hardware)
    distance_sensor_i2c_bus: int = 1
    distance_sensor_i2c_address: int = 0x29

    # Camera Configuration (for real hardware)
    camera_device_id: int = 0
    camera_width: int = 640
    camera_height: int = 480
    camera_fps: int = 30

    # Virtual Sensor Configuration
    virtual_distance_min: int = 50  # mm
    virtual_distance_max: int = 2000  # mm
    virtual_distance_noise: float = 5.0  # mm standard deviation

    # API Configuration
    api_host: str = "0.0.0.0"
    api_port: int = 8000
    api_title: str = "Smart Shelf Edge Service"
    api_version: str = "2.0.0"
    api_docs_enabled: bool = True  # Enable/disable API documentation

    # Logging
    log_level: str = "INFO"


# Global settings instance - will be initialized on first access
_settings: Optional[Settings] = None


def get_settings() -> Settings:
    """Get or create settings instance"""
    global _settings
    if _settings is None:
        _settings = Settings()
    return _settings


# Backward compatibility
settings = get_settings()


def is_virtual_mode() -> bool:
    """Check if running in virtual (mock) sensor mode"""
    return get_settings().sensor_mode == SensorMode.VIRTUAL


def is_real_mode() -> bool:
    """Check if running in real hardware mode"""
    return get_settings().sensor_mode == SensorMode.REAL


def get_redis_url() -> str:
    """Get Redis connection URL"""
    s = get_settings()
    if s.redis_password:
        return f"redis://:{s.redis_password}@{s.redis_host}:{s.redis_port}/{s.redis_db}"
    return f"redis://{s.redis_host}:{s.redis_port}/{s.redis_db}"


# Export commonly used values
SENSOR_MODE = get_settings().sensor_mode
READ_INTERVAL = get_settings().sensor_read_interval
REDIS_URL = get_redis_url()

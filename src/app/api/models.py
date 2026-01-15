"""
Pydantic models for API request/response schemas
"""

from typing import Optional, Dict, Any, List
from pydantic import BaseModel, Field
from enum import Enum


class HealthStatus(str, Enum):
    """Health status enumeration for sensors"""

    OK = "OK"
    WARNING = "WARNING"
    ERROR = "ERROR"
    UNKNOWN = "UNKNOWN"


# Status & Health Models
class HealthResponse(BaseModel):
    """Health check response"""

    status: str
    timestamp: float
    version: str
    sensor_mode: str


class SystemStatus(BaseModel):
    """System status response"""

    running: bool
    uptime_seconds: Optional[float] = None
    sensor_mode: str
    sensor_manager: Optional[Dict[str, Any]] = None
    data_loop: Optional[Dict[str, Any]] = None
    redis_connected: bool
    sensor_enabled: Optional[bool] = None


# Sensor Models
class SensorInfo(BaseModel):
    """Sensor information"""

    name: str
    type: str
    mode: str
    enabled: bool
    initialized: bool
    health_status: HealthStatus = HealthStatus.UNKNOWN
    last_error: Optional[str] = None
    last_successful_read: Optional[float] = None
    metadata: Optional[Dict[str, Any]] = None


class SensorReading(BaseModel):
    """Generic sensor reading"""

    sensor: str
    timestamp: float
    data: Dict[str, Any]


class DistanceReading(BaseModel):
    """Distance sensor reading"""

    distance_mm: float
    timestamp: float
    sensor: str
    unit: str = "mm"


class SensorHistoryResponse(BaseModel):
    """Sensor history response"""

    sensor_name: str
    count: int
    readings: List[Dict[str, Any]]


class CameraImageResponse(BaseModel):
    """Camera image capture response"""

    image: str = Field(..., description="Base64 encoded image data")
    width: int = Field(..., description="Image width in pixels")
    height: int = Field(..., description="Image height in pixels")
    timestamp: float = Field(..., description="Capture timestamp")
    frame_count: Optional[int] = Field(None, description="Frame count since start")
    format: str = Field(default="jpeg", description="Image format (jpeg, png)")


# Configuration Models
class SensorConfig(BaseModel):
    """Sensor configuration update"""

    enabled: Optional[bool] = None
    read_interval: Optional[float] = Field(None, ge=0.01, le=10.0)


class ConfigUpdateRequest(BaseModel):
    """Configuration update request for Redis"""

    sensor_enabled: Optional[bool] = Field(
        None, description="Enable/disable sensor reading"
    )
    read_interval: Optional[float] = Field(
        None, ge=0.05, le=10.0, description="Read interval in seconds"
    )
    max_history: Optional[int] = Field(
        None, ge=10, le=10000, description="Maximum history entries"
    )


class ConfigUpdateResponse(BaseModel):
    """Configuration update response"""

    success: bool
    message: str
    updated: Dict[str, Any] = Field(default_factory=dict)


class RedisConfigResponse(BaseModel):
    """Redis configuration response"""

    enabled: bool
    timestamp: Optional[float] = None


class LoopConfig(BaseModel):
    """Data loop configuration"""

    interval_s: Optional[float] = Field(
        None, ge=0.01, le=10.0, description="Read interval in seconds"
    )


# Control Models
class LoopControlRequest(BaseModel):
    """Data loop control request"""

    action: str = Field(..., pattern="^(start|stop)$")


class LoopControlResponse(BaseModel):
    """Data loop control response"""

    success: bool
    action: str
    message: str


class SensorControlResponse(BaseModel):
    """Sensor control response"""

    success: bool
    message: str
    sensor_enabled: Optional[bool] = None
    action: str


# Error Models
class ErrorResponse(BaseModel):
    """Error response"""

    error: str
    detail: Optional[str] = None
    timestamp: float

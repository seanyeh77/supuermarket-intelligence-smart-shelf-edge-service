"""
Base sensor interface
All sensors must implement this interface
"""

from abc import ABC, abstractmethod
from typing import Any, Dict, Optional
import time


class SensorBase(ABC):
    """Abstract base class for all sensors"""

    def __init__(self, name: str):
        self.name = name
        self._enabled = False
        self._health_status = "UNKNOWN"
        self._last_error: Optional[str] = None
        self._last_successful_read: Optional[float] = None
        self._is_broken = False

    @abstractmethod
    async def initialize(self) -> bool:
        """
        Initialize the sensor hardware/connection
        Returns: True if successful, False otherwise
        """
        pass

    @abstractmethod
    async def read(self) -> Any:
        """
        Read data from the sensor
        Returns: Sensor data (format depends on sensor type)
        """
        pass

    @abstractmethod
    async def close(self) -> None:
        """Clean up sensor resources"""
        pass

    async def enable(self) -> bool:
        """Enable the sensor"""
        if self._is_broken:
            return False
        self._enabled = True
        return True

    async def disable(self) -> bool:
        """Disable the sensor"""
        if self._is_broken:
            return False
        self._enabled = False
        return True

    def is_enabled(self) -> bool:
        """Check if sensor is enabled"""
        return self._enabled

    def _update_health_ok(self) -> None:
        """Update health status to OK after successful read"""
        self._health_status = "OK"
        self._last_error = None
        self._last_successful_read = time.time()

    def _update_health_error(self, error_msg: str) -> None:
        """Update health status to ERROR and record error message"""
        self._health_status = "ERROR"
        self._last_error = error_msg

    def get_health_status(self) -> str:
        """Get current health status"""
        return self._health_status

    def get_last_error(self) -> Optional[str]:
        """Get last error message"""
        return self._last_error

    def get_last_successful_read(self) -> Optional[float]:
        """Get timestamp of last successful read"""
        return self._last_successful_read

    def is_broken(self) -> bool:
        """Check if sensor is broken"""
        return self._is_broken

    def mark_as_broken(self) -> None:
        """Mark sensor as broken"""
        self._is_broken = True
        self._update_health_error("Sensor is broken")

    def mark_as_fixed(self) -> None:
        """Mark sensor as fixed/working"""
        self._is_broken = False
        if self._health_status == "ERROR" and self._last_error == "Sensor is broken":
            self._health_status = "UNKNOWN"
            self._last_error = None

    @abstractmethod
    def get_info(self) -> Dict[str, Any]:
        """
        Get sensor information
        Returns: Dictionary with sensor metadata
        """
        pass

"""
Base sensor interface
All sensors must implement this interface
"""
from abc import ABC, abstractmethod
from typing import Any, Dict


class SensorBase(ABC):
    """Abstract base class for all sensors"""
    
    def __init__(self, name: str):
        self.name = name
        self._enabled = False
    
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
        self._enabled = True
        return True
    
    async def disable(self) -> bool:
        """Disable the sensor"""
        self._enabled = False
        return True
    
    def is_enabled(self) -> bool:
        """Check if sensor is enabled"""
        return self._enabled
    
    @abstractmethod
    def get_info(self) -> Dict[str, Any]:
        """
        Get sensor information
        Returns: Dictionary with sensor metadata
        """
        pass

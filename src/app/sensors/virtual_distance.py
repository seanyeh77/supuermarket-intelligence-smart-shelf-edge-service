"""
Virtual (Mock) Distance Sensor
Generates realistic dummy data for testing without hardware
"""

import asyncio
import random
import time
from typing import Dict, Any
from .base import SensorBase


class VirtualDistanceSensor(SensorBase):
    """Mock distance sensor that generates simulated data"""

    def __init__(
        self,
        name: str = "VirtualDistanceSensor",
        min_distance: int = 50,
        max_distance: int = 2000,
        noise_std: float = 5.0,
    ):
        super().__init__(name)
        self.min_distance = min_distance  # mm
        self.max_distance = max_distance  # mm
        self.noise_std = noise_std  # mm
        self._baseline_distance = 500  # mm, simulated shelf empty state
        self._is_initialized = False

    async def initialize(self) -> bool:
        """Initialize the virtual sensor"""
        await asyncio.sleep(0.01)  # Simulate initialization delay
        self._is_initialized = True
        self._enabled = True
        return True

    async def read(self) -> Dict[str, Any]:
        """
        Read simulated distance measurement
        Returns: Dictionary with distance in mm and timestamp
        """
        try:
            if not self._is_initialized:
                error_msg = f"{self.name} is not initialized"
                self._update_health_error(error_msg)
                raise RuntimeError(error_msg)

            if not self._enabled:
                error_msg = f"{self.name} is disabled"
                self._update_health_error(error_msg)
                raise RuntimeError(error_msg)

            # Simulate a slowly changing distance with random walk
            # This mimics products being placed/removed from shelf
            change = random.gauss(0, 10)  # Slow drift
            self._baseline_distance += change

            # Clamp to valid range
            self._baseline_distance = max(
                self.min_distance, min(self.max_distance, self._baseline_distance)
            )

            # Add measurement noise
            noise = random.gauss(0, self.noise_std)
            measured_distance = self._baseline_distance + noise

            # Clamp final measurement
            measured_distance = max(
                self.min_distance, min(self.max_distance, measured_distance)
            )

            # Update health status on successful read
            self._update_health_ok()

            return {
                "distance_mm": round(measured_distance, 2),
                "timestamp": time.time(),
                "sensor": self.name,
                "unit": "mm",
            }
        except Exception as e:
            # Catch any unexpected errors and update health
            error_msg = str(e)
            self._update_health_error(error_msg)
            raise

    async def close(self) -> None:
        """Clean up sensor resources"""
        self._is_initialized = False
        self._enabled = False

    def get_info(self) -> Dict[str, Any]:
        """Get sensor information"""
        return {
            "name": self.name,
            "type": "distance",
            "mode": "virtual",
            "enabled": self._enabled,
            "initialized": self._is_initialized,
            "health_status": self._health_status,
            "last_error": self._last_error,
            "last_successful_read": self._last_successful_read,
            "range_mm": {"min": self.min_distance, "max": self.max_distance},
            "noise_std_mm": self.noise_std,
        }

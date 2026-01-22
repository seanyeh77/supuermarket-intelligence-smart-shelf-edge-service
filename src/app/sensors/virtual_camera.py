"""
Virtual (Mock) Camera Sensor
Generates dummy image data for testing without hardware
"""

import asyncio
import time
from typing import Dict, Any
from .base import SensorBase


class VirtualCamera(SensorBase):
    """Mock camera that generates simulated image data"""

    def __init__(
        self,
        name: str = "VirtualCamera",
        width: int = 640,
        height: int = 480,
        fps: int = 30,
    ):
        super().__init__(name)
        self.width = width
        self.height = height
        self.fps = fps
        self._is_initialized = False
        self._frame_count = 0

    async def initialize(self) -> bool:
        """Initialize the virtual camera"""
        await asyncio.sleep(0.02)  # Simulate initialization delay
        self._is_initialized = True
        self._enabled = True
        self._frame_count = 0
        return True

    async def read(self) -> Dict[str, Any]:
        """
        Read simulated camera frame with dummy image data
        Returns: Dictionary with frame data including base64 encoded image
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

            self._frame_count += 1

            # Create a minimal 1x1 pixel PNG (base64 encoded)
            # This is just a placeholder for testing
            dummy_png = "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg=="

            # Update health on successful read
            self._update_health_ok()

            # Return data format consistent with RealCamera
            return {
                "success": True,
                "timestamp": time.time(),
                "sensor": self.name,
                "width": self.width,
                "height": self.height,
                "frame_data": dummy_png,
                "frame_count": self._frame_count,
                "format": "png",
                "encoding": "base64",
            }
        except Exception as e:
            error_msg = str(e)
            self._update_health_error(error_msg)
            raise

    async def capture_frame(self) -> Dict[str, Any]:
        """
        Capture a single frame with dummy image data
        Returns: Dictionary with base64 encoded dummy image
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

            self._frame_count += 1

            # Create a minimal 1x1 pixel PNG (base64 encoded)
            # This is just a placeholder - in production you might generate
            # a proper test pattern or use a sample image
            dummy_png = "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg=="

            # Update health on successful capture
            self._update_health_ok()

            return {
                "frame_id": self._frame_count,
                "timestamp": time.time(),
                "width": self.width,
                "height": self.height,
                "sensor": self.name,
                "format": "PNG",
                "has_frame": True,
                "image_base64": dummy_png,
            }
        except Exception as e:
            error_msg = str(e)
            self._update_health_error(error_msg)
            raise

    async def close(self) -> None:
        """Clean up camera resources"""
        self._is_initialized = False
        self._enabled = False
        self._frame_count = 0

    def get_info(self) -> Dict[str, Any]:
        """Get camera information"""
        return {
            "name": self.name,
            "type": "camera",
            "mode": "virtual",
            "enabled": self._enabled,
            "initialized": self._is_initialized,
            "health_status": self._health_status,
            "last_error": self._last_error,
            "last_successful_read": self._last_successful_read,
            "resolution": {"width": self.width, "height": self.height},
            "fps": self.fps,
            "frame_count": self._frame_count,
        }

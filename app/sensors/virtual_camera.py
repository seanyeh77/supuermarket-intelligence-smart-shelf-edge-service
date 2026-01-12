"""
Virtual (Mock) Camera Sensor
Generates dummy image data for testing without hardware
"""
import asyncio
import time
import base64
from typing import Dict, Any, Optional
from .base import SensorBase


class VirtualCamera(SensorBase):
    """Mock camera that generates simulated image data"""
    
    def __init__(self, name: str = "VirtualCamera",
                 width: int = 640,
                 height: int = 480,
                 fps: int = 30):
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
        Read simulated camera frame
        Returns: Dictionary with frame metadata (no actual image data by default)
        """
        if not self._is_initialized:
            raise RuntimeError(f"{self.name} is not initialized")
        
        if not self._enabled:
            raise RuntimeError(f"{self.name} is disabled")
        
        self._frame_count += 1
        
        # Return metadata only (no actual frame data to save memory)
        # In a real implementation, this would include the actual frame
        return {
            "frame_id": self._frame_count,
            "timestamp": time.time(),
            "width": self.width,
            "height": self.height,
            "sensor": self.name,
            "format": "RGB",
            "has_frame": False,  # Set to True when actual frame is needed
            "note": "Virtual camera - no actual image data"
        }
    
    async def capture_frame(self) -> Dict[str, Any]:
        """
        Capture a single frame with dummy image data
        Returns: Dictionary with base64 encoded dummy image
        """
        if not self._is_initialized:
            raise RuntimeError(f"{self.name} is not initialized")
        
        if not self._enabled:
            raise RuntimeError(f"{self.name} is disabled")
        
        self._frame_count += 1
        
        # Create a minimal 1x1 pixel PNG (base64 encoded)
        # This is just a placeholder - in production you might generate
        # a proper test pattern or use a sample image
        dummy_png = "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg=="
        
        return {
            "frame_id": self._frame_count,
            "timestamp": time.time(),
            "width": self.width,
            "height": self.height,
            "sensor": self.name,
            "format": "PNG",
            "has_frame": True,
            "image_base64": dummy_png
        }
    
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
            "resolution": {
                "width": self.width,
                "height": self.height
            },
            "fps": self.fps,
            "frame_count": self._frame_count
        }

"""
Sensor factory for creating appropriate sensor instances based on configuration
"""

from app.config import get_settings, is_virtual_mode
from .base import SensorBase
from .virtual_distance import VirtualDistanceSensor
from .virtual_camera import VirtualCamera
from .real_distance import RealDistanceSensor
from .real_camera import RealCamera

settings = get_settings()


def create_distance_sensor() -> SensorBase:
    """
    Create a distance sensor based on current configuration
    Returns: VirtualDistanceSensor or RealDistanceSensor
    """
    if is_virtual_mode():
        return VirtualDistanceSensor(
            min_distance=settings.virtual_distance_min,
            max_distance=settings.virtual_distance_max,
            noise_std=settings.virtual_distance_noise,
        )
    else:
        # Real VL53L0X sensor for Raspberry Pi
        # Requires: adafruit-circuitpython-vl53l0x
        return RealDistanceSensor(
            measurement_timing_budget=200000,  # 200ms
            name="distance",
        )


def create_camera() -> SensorBase:
    """
    Create a camera based on current configuration
    Returns: VirtualCamera or RealCamera
    """
    if is_virtual_mode():
        return VirtualCamera(
            width=settings.camera_width,
            height=settings.camera_height,
            fps=settings.camera_fps,
        )
    else:
        # Real camera using OpenCV
        # Requires: opencv-python
        return RealCamera(
            width=settings.camera_width,
            height=settings.camera_height,
            camera_id=0,  # Default camera
            fps=settings.camera_fps,
            name="camera",
        )

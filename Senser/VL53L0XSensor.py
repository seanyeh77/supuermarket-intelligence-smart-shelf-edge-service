#!/usr/bin/env python3
"""
sensor_reader.py

Generic sensor reader framework with support for multiple sensor types.
Runs in background and updates global application state.

Author: Expert Python Developer
Date: October 31, 2025
"""

from typing import Optional, Dict, Any
from Senser.SensorBase import BaseSensor


class VL53L0XSensor(BaseSensor):
    """Concrete VL53L0X distance sensor implementation."""

    name = "vl53l0x"

    def __init__(self, i2c_bus: Optional[object] = None, measurement_timing_budget: int = 200000) -> None:
        super().__init__()
        '''
        Initialize the VL53L0X sensor.
        Args:
            i2c_bus: Optional I2C bus object. If None, default bus will be used.
            measurement_timing_budget: Measurement timing budget in microseconds.
        '''
        import board
        import adafruit_vl53l0x

        self._i2c = i2c_bus or board.I2C()
        self._sensor = adafruit_vl53l0x.VL53L0X(self._i2c)
        self._sensor.measurement_timing_budget = measurement_timing_budget

    def read(self) -> Dict[str, Any]:
        """Read distance from VL53L0X sensor."""
        return {"distance_mm": float(self._sensor.range)}

    def is_available(self) -> bool:
        """Check if the sensor hardware is available."""
        try:

            return not (self._sensor.range is None or self._sensor.range <= 0)
        except Exception:
            return False

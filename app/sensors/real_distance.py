"""
Real VL53L0X Distance Sensor Implementation
Hardware implementation using Adafruit CircuitPython library
"""
import logging
from typing import Dict, Any, Optional
from .base import SensorBase

logger = logging.getLogger(__name__)


class RealDistanceSensor(SensorBase):
    """
    Real VL53L0X distance sensor implementation for Raspberry Pi
    Requires I2C connection and adafruit-circuitpython-vl53l0x library
    """
    
    def __init__(
        self,
        i2c_bus: Optional[object] = None,
        measurement_timing_budget: int = 200000,
        name: str = "distance"
    ):
        """
        Initialize VL53L0X distance sensor
        
        Args:
            i2c_bus: Optional I2C bus object. If None, default board.I2C() will be used
            measurement_timing_budget: Measurement timing budget in microseconds (default: 200ms)
            name: Sensor name for identification
        """
        super().__init__(name=name)
        self._i2c_bus = i2c_bus
        self._measurement_timing_budget = measurement_timing_budget
        self._sensor = None
        self._initialized = False
    
    async def initialize(self) -> bool:
        """
        Initialize the VL53L0X sensor hardware
        
        Returns:
            True if initialization successful, False otherwise
        """
        try:
            import board
            import adafruit_vl53l0x
            
            # Initialize I2C bus
            if self._i2c_bus is None:
                self._i2c_bus = board.I2C()
            
            # Initialize sensor
            self._sensor = adafruit_vl53l0x.VL53L0X(self._i2c_bus)
            self._sensor.measurement_timing_budget = self._measurement_timing_budget
            
            # Test read to verify sensor is working
            test_reading = self._sensor.range
            if test_reading is None or test_reading <= 0:
                logger.error("VL53L0X sensor test read failed")
                return False
            
            self._initialized = True
            self._enabled = True
            logger.info(f"VL53L0X sensor initialized successfully (test reading: {test_reading}mm)")
            return True
            
        except ImportError as e:
            logger.error(f"Failed to import required libraries: {e}")
            logger.error("Install with: pip install adafruit-circuitpython-vl53l0x")
            return False
        except Exception as e:
            logger.error(f"Failed to initialize VL53L0X sensor: {e}")
            return False
    
    async def read(self) -> Dict[str, Any]:
        """
        Read distance from VL53L0X sensor
        
        Returns:
            Dictionary with distance reading in millimeters and timestamp
        """
        import time
        
        if not self._initialized or self._sensor is None:
            return {
                "distance_mm": None,
                "timestamp": time.time(),
                "sensor": self.name,
                "error": "Sensor not initialized"
            }
        
        if not self._enabled:
            return {
                "distance_mm": None,
                "timestamp": time.time(),
                "sensor": self.name,
                "error": "Sensor disabled"
            }
        
        try:
            # Read distance from sensor
            distance = self._sensor.range
            
            if distance is None or distance <= 0:
                return {
                    "distance_mm": None,
                    "timestamp": time.time(),
                    "sensor": self.name,
                    "error": "Invalid reading"
                }
            
            return {
                "distance_mm": float(distance),
                "timestamp": time.time(),
                "sensor": self.name,
                "unit": "mm"
            }
            
        except Exception as e:
            logger.error(f"Error reading VL53L0X sensor: {e}")
            return {
                "distance_mm": None,
                "timestamp": time.time(),
                "sensor": self.name,
                "error": str(e)
            }
    
    async def close(self) -> None:
        """
        Clean up sensor resources
        """
        try:
            self._enabled = False
            self._initialized = False
            # VL53L0X doesn't require explicit cleanup, but we can release the reference
            self._sensor = None
            logger.info("VL53L0X sensor closed")
        except Exception as e:
            logger.error(f"Error closing VL53L0X sensor: {e}")
    
    def get_info(self) -> Dict[str, Any]:
        """
        Get sensor information and metadata
        
        Returns:
            Dictionary with sensor details
        """
        return {
            "name": self.name,
            "type": "vl53l0x",
            "mode": "REAL",
            "enabled": self._enabled,
            "initialized": self._initialized,
            "measurement_timing_budget": self._measurement_timing_budget,
            "range": "30-1000mm (typical)",
            "accuracy": "±3%",
            "interface": "I2C"
        }
    
    def is_available(self) -> bool:
        """
        Check if the sensor hardware is available and responding
        
        Returns:
            True if sensor is available, False otherwise
        """
        if not self._initialized or self._sensor is None:
            return False
        
        try:
            reading = self._sensor.range
            return reading is not None and reading > 0
        except Exception:
            return False

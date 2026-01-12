"""
SensorManager - Core loop for continuous sensor reading
Implements 3Hz sensor reading and Redis storage
"""
import asyncio
import json
import logging
import time
from typing import Optional, Dict, Any
from redis.asyncio.client import Redis as AsyncRedis
from app.sensors import create_distance_sensor, SensorBase

logger = logging.getLogger(__name__)


class SensorManager:
    """
    Manages the core sensor reading loop
    - Reads distance sensor at 3Hz (333ms intervals)
    - Stores data in Redis list (sensor:distance:history)
    - Checks Redis config for enable/disable flag
    """
    
    def __init__(
        self, 
        redis_host: str = "localhost",
        redis_port: int = 6379,
        redis_db: int = 0,
        read_interval: float = 0.333,  # 3Hz
        max_history: int = 1000
    ):
        self.redis_host = redis_host
        self.redis_port = redis_port
        self.redis_db = redis_db
        self.read_interval = read_interval
        self.max_history = max_history
        
        self._redis_client: Optional[AsyncRedis] = None
        self._distance_sensor: Optional[SensorBase] = None
        self._running = False
        self._loop_task: Optional[asyncio.Task] = None
        
        # Statistics
        self._read_count = 0
        self._error_count = 0
    
    async def initialize(self) -> bool:
        """
        Initialize Redis connection and distance sensor
        Returns: True if successful
        """
        try:
            # Connect to Redis
            self._redis_client = AsyncRedis(
                host=self.redis_host,
                port=self.redis_port,
                db=self.redis_db,
                decode_responses=True,
                socket_connect_timeout=5,
                socket_keepalive=True
            )
            
            # Test connection
            await self._redis_client.ping() # pyright: ignore[reportGeneralTypeIssues]
            logger.info(f"SensorManager connected to Redis at {self.redis_host}:{self.redis_port}")
            
            # Create and initialize distance sensor
            self._distance_sensor = create_distance_sensor()
            await self._distance_sensor.initialize()
            logger.info("SensorManager initialized distance sensor")
            
            return True
        except Exception as e:
            logger.error(f"Failed to initialize SensorManager: {e}")
            raise
    
    async def start(self) -> None:
        """Start the sensor reading loop"""
        if self._running:
            logger.warning("SensorManager loop is already running")
            return
        
        self._running = True
        self._loop_task = asyncio.create_task(self._run_loop())
        logger.info(f"SensorManager started (interval: {self.read_interval}s)")
    
    async def stop(self) -> None:
        """Stop the sensor reading loop"""
        if not self._running:
            logger.warning("SensorManager loop is not running")
            return
        
        self._running = False
        
        if self._loop_task:
            self._loop_task.cancel()
            try:
                await self._loop_task
            except asyncio.CancelledError:
                pass
        
        logger.info("SensorManager stopped")
    
    async def shutdown(self) -> None:
        """Shutdown and cleanup all resources"""
        await self.stop()
        
        if self._distance_sensor:
            await self._distance_sensor.close()
        
        if self._redis_client:
            await self._redis_client.aclose()
            logger.info("SensorManager shutdown complete")
    
    async def _run_loop(self) -> None:
        """
        Main sensor reading loop
        - Runs at 3Hz (every 333ms)
        - Checks Redis config for enabled flag
        - Reads sensor and stores in Redis list
        """
        logger.info("SensorManager sensor reading loop started")
        
        while self._running:
            try:
                # Check if sensor reading is enabled from Redis config
                enabled = await self._is_sensor_enabled()
                
                if enabled and self._distance_sensor:
                    # Read sensor
                    reading = await self._distance_sensor.read()
                    
                    # Prepare data for storage
                    data = {
                        "timestamp": reading["timestamp"],
                        "distance_mm": reading["distance_mm"]
                    }
                    
                    # Store in Redis list
                    await self._store_reading(data)
                    
                    self._read_count += 1
                    
                    # Log every 100 readings
                    if self._read_count % 100 == 0:
                        logger.debug(f"SensorManager: {self._read_count} readings completed")
                
            except Exception as e:
                self._error_count += 1
                logger.error(f"Error in sensor loop (error #{self._error_count}): {e}")
            
            # Wait for next interval
            await asyncio.sleep(self.read_interval)
    
    async def _is_sensor_enabled(self) -> bool:
        """
        Check if sensor reading is enabled from Redis config
        Returns: True if enabled, False otherwise
        """
        try:
            if self._redis_client:
                config_json = await self._redis_client.get("sensor:config")
                if config_json and isinstance(config_json, (str, bytes)):
                    config = json.loads(config_json)
                    return config.get("enabled", True)
            # Default to enabled if no config exists
            return True
        except Exception as e:
            logger.warning(f"Failed to read sensor config from Redis: {e}")
            # Default to enabled on error
            return True
    
    async def _store_reading(self, data: Dict[str, Any]) -> None:
        """
        Store sensor reading in Redis list
        Args:
            data: Dictionary with timestamp and distance_mm
        """
        # Convert to JSON string
        data_json = json.dumps(data)
        
        # Push to list (newest first)
        if self._redis_client:
            await self._redis_client.lpush("sensor:distance:history", data_json)  # type: ignore[misc]  # pyright: ignore[reportGeneralTypeIssues]
            
            # Trim to max length
            await self._redis_client.ltrim("sensor:distance:history", 0, self.max_history - 1)  # type: ignore[misc]  # pyright: ignore[reportGeneralTypeIssues]
    
    def get_stats(self) -> Dict[str, Any]:
        """
        Get loop statistics
        Returns: Dictionary with stats
        """
        return {
            "running": self._running,
            "read_count": self._read_count,
            "error_count": self._error_count,
            "frequency_hz": round(1.0 / self.read_interval, 2),
            "interval_s": self.read_interval,
            "max_history": self.max_history
        }


# Global sensor manager instance (can be used by other modules)
sensor_manager: Optional[SensorManager] = None


def get_sensor_manager() -> Optional[SensorManager]:
    """Get the global sensor manager instance"""
    return sensor_manager


def set_sensor_manager(manager: SensorManager) -> None:
    """Set the global sensor manager instance"""
    global sensor_manager
    sensor_manager = manager

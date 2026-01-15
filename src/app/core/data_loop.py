"""
Background data loop for sensor reading and Redis persistence
Implements 3Hz (333ms) sensor reading loop
"""

import asyncio
import logging
from datetime import datetime, timezone
from typing import Optional
from app.config import get_settings
from app.sensors import create_distance_sensor, SensorBase
from .redis_client import redis_client

logger = logging.getLogger(__name__)
settings = get_settings()


class DataLoop:
    """Background loop for continuous sensor data collection"""

    def __init__(self):
        self._distance_sensor: Optional[SensorBase] = None
        self._running = False
        self._task: Optional[asyncio.Task] = None
        self._read_interval = settings.sensor_read_interval
        self._read_count = 0
        self._error_count = 0

    async def initialize(self) -> bool:
        """
        Initialize sensors and Redis connection
        Returns: True if successful
        """
        try:
            # Connect to Redis
            await redis_client.connect()

            # Create and initialize distance sensor
            self._distance_sensor = create_distance_sensor()
            await self._distance_sensor.initialize()

            logger.info("DataLoop initialized successfully")
            return True
        except Exception as e:
            logger.error(f"Failed to initialize DataLoop: {e}")
            raise

    async def start(self) -> None:
        """Start the background data collection loop"""
        if self._running:
            logger.warning("DataLoop is already running")
            return

        self._running = True
        self._task = asyncio.create_task(self._run_loop())
        logger.info(f"DataLoop started (interval: {self._read_interval}s)")

        # Store state in Redis
        await redis_client.set_state(
            "loop_status",
            {
                "running": True,
                "started_at": datetime.now(timezone.utc).isoformat(),
                "interval_s": self._read_interval,
            },
        )

    async def stop(self) -> None:
        """Stop the background data collection loop"""
        if not self._running:
            logger.warning("DataLoop is not running")
            return

        self._running = False

        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass

        logger.info("DataLoop stopped")

        # Update state in Redis
        await redis_client.set_state(
            "loop_status",
            {
                "running": False,
                "stopped_at": datetime.now(timezone.utc).isoformat(),
                "total_reads": self._read_count,
                "total_errors": self._error_count,
            },
        )

    async def shutdown(self) -> None:
        """Shutdown and cleanup resources"""
        await self.stop()

        if self._distance_sensor:
            await self._distance_sensor.close()

        await redis_client.close()
        logger.info("DataLoop shutdown complete")

    async def _run_loop(self) -> None:
        """Main loop - reads sensor every 333ms and writes to Redis"""
        logger.info("Starting sensor read loop...")

        while self._running:
            try:
                # Read sensor data
                data = await self._distance_sensor.read()
                self._read_count += 1

                # Store in Redis (both latest and history)
                sensor_name = self._distance_sensor.name
                await redis_client.set_sensor_data(sensor_name, data)
                await redis_client.append_sensor_reading(
                    sensor_name, data, max_length=1000
                )

                # Log every 100 readings
                if self._read_count % 100 == 0:
                    logger.debug(f"Read {self._read_count} sensor samples")

            except Exception as e:
                self._error_count += 1
                logger.error(f"Error in data loop (error #{self._error_count}): {e}")
                # Note: Sensor health is already updated by the sensor's read() method
                # Continue running the loop even if sensor fails

            # Wait for next interval
            await asyncio.sleep(self._read_interval)

    def get_stats(self) -> dict:
        """
        Get loop statistics
        Returns: Dictionary with loop stats
        """
        return {
            "running": self._running,
            "read_count": self._read_count,
            "error_count": self._error_count,
            "interval_s": self._read_interval,
            "frequency_hz": round(1.0 / self._read_interval, 2),
            "sensor_info": self._distance_sensor.get_info()
            if self._distance_sensor
            else None,
        }


# Global data loop instance
data_loop = DataLoop()

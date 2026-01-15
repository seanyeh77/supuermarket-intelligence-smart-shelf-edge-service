"""
Redis client wrapper for edge service
Handles all Redis operations for data persistence and buffering
"""

import json
import logging
import time
from typing import Any, Dict, List, Optional
import redis.asyncio as redis
from app.config import settings

logger = logging.getLogger(__name__)


class RedisClient:
    """Async Redis client for edge service"""

    def __init__(self):
        self._client: Optional[redis.Redis] = None
        self._key_prefix = settings.redis_key_prefix

    async def connect(self) -> bool:
        """
        Establish connection to Redis
        Returns: True if successful
        """
        try:
            self._client = redis.Redis(
                host=settings.redis_host,
                port=settings.redis_port,
                db=settings.redis_db,
                password=settings.redis_password,
                decode_responses=True,
                socket_connect_timeout=5,
                socket_keepalive=True,
            )
            # Test connection
            await self._client.ping()
            logger.info(
                f"Connected to Redis at {settings.redis_host}:{settings.redis_port}"
            )
            return True
        except Exception as e:
            logger.error(f"Failed to connect to Redis: {e}")
            raise

    async def close(self) -> None:
        """Close Redis connection"""
        if self._client:
            await self._client.aclose()
            logger.info("Redis connection closed")

    def _make_key(self, key: str) -> str:
        """Add prefix to key"""
        return f"{self._key_prefix}{key}"

    async def set_sensor_data(self, sensor_name: str, data: Dict[str, Any]) -> bool:
        """
        Store sensor reading with timestamp
        Args:
            sensor_name: Name of the sensor
            data: Sensor data dictionary
        Returns: True if successful
        """
        try:
            key = self._make_key(f"sensor:{sensor_name}:latest")
            await self._client.set(key, json.dumps(data))
            return True
        except Exception as e:
            logger.error(f"Failed to store sensor data: {e}")
            return False

    async def get_sensor_data(self, sensor_name: str) -> Optional[Dict[str, Any]]:
        """
        Get latest sensor reading
        Args:
            sensor_name: Name of the sensor
        Returns: Sensor data dictionary or None
        """
        try:
            key = self._make_key(f"sensor:{sensor_name}:latest")
            data = await self._client.get(key)
            return json.loads(data) if data else None
        except Exception as e:
            logger.error(f"Failed to get sensor data: {e}")
            return None

    async def append_sensor_reading(
        self, sensor_name: str, data: Dict[str, Any], max_length: int = 1000, ttl_seconds: int = 300
    ) -> bool:
        """
        Append sensor reading to time-series sorted set
        Args:
            sensor_name: Name of the sensor
            data: Sensor data dictionary
            max_length: Maximum number of readings to keep
            ttl_seconds: Time to live in seconds (default: 300 = 5 minutes)
        Returns: True if successful
        """
        try:
            key = self._make_key(f"sensor:{sensor_name}:history")
            current_time = time.time()
            
            # Add data with current timestamp as score
            await self._client.zadd(
                key, 
                {json.dumps(data): current_time}
            )
            
            # Remove entries older than ttl_seconds
            cutoff_time = current_time - ttl_seconds
            await self._client.zremrangebyscore(key, '-inf', cutoff_time)
            
            # Also trim to max_length (keep newest entries)
            count = await self._client.zcard(key)
            if count > max_length:
                await self._client.zremrangebyrank(key, 0, count - max_length - 1)
            
            return True
        except Exception as e:
            logger.error(f"Failed to append sensor reading: {e}")
            return False

    async def get_sensor_history(
        self, sensor_name: str, time_range_ms: int = 300000, ttl_seconds: int = 300
    ) -> List[Dict[str, Any]]:
        """
        Get sensor reading history within time range (newest first)
        Args:
            sensor_name: Name of the sensor
            time_range_ms: Time range in milliseconds to look back (default: 300000 = 5 minutes)
            ttl_seconds: Time to live in seconds for cleanup (default: 300 = 5 minutes)
        Returns: List of sensor readings with timestamps
        """
        try:
            key = self._make_key(f"sensor:{sensor_name}:history")
            current_time = time.time()
            
            # Remove expired entries first (based on TTL)
            cutoff_time = current_time - ttl_seconds
            await self._client.zremrangebyscore(key, '-inf', cutoff_time)
            
            # Calculate time range for query (convert ms to seconds)
            time_range_seconds = time_range_ms / 1000.0
            start_time = current_time - time_range_seconds
            
            # Get entries within time range with scores (timestamps)
            data_with_scores = await self._client.zrevrangebyscore(
                key, current_time, start_time, withscores=True
            )
            
            # Parse and return with timestamps
            result = []
            for data_str, timestamp in data_with_scores:
                reading = json.loads(data_str)
                reading['redis_timestamp'] = timestamp
                result.append(reading)
            
            return result
        except Exception as e:
            logger.error(f"Failed to get sensor history: {e}")
            return []

    async def set_state(self, key: str, value: Any) -> bool:
        """
        Set application state
        Args:
            key: State key
            value: State value (will be JSON serialized)
        Returns: True if successful
        """
        try:
            state_key = self._make_key(f"state:{key}")
            await self._client.set(state_key, json.dumps(value))
            return True
        except Exception as e:
            logger.error(f"Failed to set state: {e}")
            return False

    async def get_state(self, key: str) -> Optional[Any]:
        """
        Get application state
        Args:
            key: State key
        Returns: State value or None
        """
        try:
            state_key = self._make_key(f"state:{key}")
            data = await self._client.get(state_key)
            return json.loads(data) if data else None
        except Exception as e:
            logger.error(f"Failed to get state: {e}")
            return None

    async def publish(self, channel: str, message: Dict[str, Any]) -> int:
        """
        Publish message to Redis pub/sub channel
        Args:
            channel: Channel name
            message: Message data
        Returns: Number of subscribers that received the message
        """
        try:
            full_channel = self._make_key(channel)
            result = await self._client.publish(full_channel, json.dumps(message))
            return result
        except Exception as e:
            logger.error(f"Failed to publish message: {e}")
            return 0

    async def get_keys(self, pattern: str = "*") -> List[str]:
        """
        Get all keys matching pattern
        Args:
            pattern: Key pattern (wildcards supported)
        Returns: List of matching keys
        """
        try:
            full_pattern = self._make_key(pattern)
            keys = await self._client.keys(full_pattern)
            # Remove prefix from results
            prefix_len = len(self._key_prefix)
            return [k[prefix_len:] for k in keys]
        except Exception as e:
            logger.error(f"Failed to get keys: {e}")
            return []


# Global Redis client instance
redis_client = RedisClient()

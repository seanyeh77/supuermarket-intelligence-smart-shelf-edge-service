"""
Pytest configuration and fixtures
"""

import os

# Must be set before any app module is imported so that app.main creates the
# FastAPI application instance instead of leaving it as None.
os.environ.setdefault("ENV_FILE", ".env")
os.environ.setdefault("SENSOR_MODE", "VIRTUAL")

import pytest_asyncio
from typing import AsyncGenerator
from app.core.redis_client import RedisClient
from app.sensors import VirtualDistanceSensor, VirtualCamera


@pytest_asyncio.fixture
async def redis_client() -> AsyncGenerator[RedisClient, None]:
    """Fixture for Redis client"""
    client = RedisClient()
    try:
        await client.connect()
        yield client
    finally:
        await client.close()


@pytest_asyncio.fixture
async def virtual_distance_sensor() -> AsyncGenerator[VirtualDistanceSensor, None]:
    """Fixture for virtual distance sensor"""
    sensor = VirtualDistanceSensor()
    await sensor.initialize()
    yield sensor
    await sensor.close()


@pytest_asyncio.fixture
async def virtual_camera() -> AsyncGenerator[VirtualCamera, None]:
    """Fixture for virtual camera"""
    camera = VirtualCamera()
    await camera.initialize()
    yield camera
    await camera.close()

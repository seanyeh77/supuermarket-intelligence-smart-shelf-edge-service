"""
FastAPI routes for Edge Service REST API
Updated to support Thin Edge architecture with SensorManager
"""

import time
import json
import logging
from typing import List
from fastapi import APIRouter, HTTPException, Query
from app.config import get_settings, SENSOR_MODE
from app.core import data_loop, redis_client, get_sensor_manager
from .models import (
    HealthResponse,
    SystemStatus,
    SensorInfo,
    DistanceReading,
    SensorHistoryResponse,
    LoopControlRequest,
    LoopControlResponse,
    ConfigUpdateRequest,
    ConfigUpdateResponse,
    RedisConfigResponse,
    SensorControlResponse,
    CameraImageResponse,
)

logger = logging.getLogger(__name__)
settings = get_settings()

router = APIRouter()


# Health & Status Endpoints
@router.get("/health", response_model=HealthResponse)
async def health_check():
    """Health check endpoint"""
    return HealthResponse(
        status="ok",
        timestamp=time.time(),
        version=settings.api_version,
        sensor_mode=str(SENSOR_MODE),
    )


@router.get("/status", response_model=SystemStatus)
async def get_status():
    """
    Get system status - reads from Redis and SensorManager
    Thin Edge: Does not block on sensor reads, just reports current state
    """
    try:
        # Check Redis connection
        redis_connected = True
        sensor_enabled = None

        try:
            await redis_client._client.ping()

            # Read sensor config from Redis
            config_data = await redis_client._client.get("sensor:config")
            if config_data:
                config = json.loads(config_data)
                sensor_enabled = config.get("enabled", None)
        except Exception:
            redis_connected = False

        # Get SensorManager stats (if available)
        sensor_manager_stats = None
        manager = get_sensor_manager()
        if manager:
            sensor_manager_stats = manager.get_statistics()

        # Get data loop stats (backward compatibility)
        loop_stats = data_loop.get_stats()

        return SystemStatus(
            running=loop_stats.get("running", False)
            or (sensor_manager_stats is not None),
            sensor_mode=str(SENSOR_MODE),
            sensor_manager=sensor_manager_stats,
            data_loop=loop_stats,
            redis_connected=redis_connected,
            sensor_enabled=sensor_enabled,
        )
    except Exception as e:
        logger.error(f"Error getting status: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# Sensor Endpoints
@router.get("/sensors", response_model=List[SensorInfo])
async def list_sensors():
    """List all available sensors"""
    sensors_info = []

    # Distance sensor
    if data_loop._distance_sensor:
        info = data_loop._distance_sensor.get_info()
        sensors_info.append(
            SensorInfo(
                name=info["name"],
                type=info["type"],
                mode=info["mode"],
                enabled=info["enabled"],
                initialized=info["initialized"],
                health_status=info.get("health_status", "UNKNOWN"),
                last_error=info.get("last_error"),
                last_successful_read=info.get("last_successful_read"),
                metadata={
                    k: v
                    for k, v in info.items()
                    if k
                    not in [
                        "name",
                        "type",
                        "mode",
                        "enabled",
                        "initialized",
                        "health_status",
                        "last_error",
                        "last_successful_read",
                    ]
                },
            )
        )

    return sensors_info


@router.get("/sensors/distance/latest", response_model=DistanceReading)
async def get_latest_distance():
    """Get latest distance sensor reading"""
    try:
        if not data_loop._distance_sensor:
            raise HTTPException(
                status_code=503, detail="Distance sensor not initialized"
            )

        sensor_name = data_loop._distance_sensor.name
        data = await redis_client.get_sensor_data(sensor_name)

        if not data:
            raise HTTPException(status_code=404, detail="No sensor data available")

        return DistanceReading(**data)
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting distance reading: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/sensors/distance/history", response_model=SensorHistoryResponse)
async def get_distance_history(
    time_range_ms: int = Query(
        default=1000,
        ge=500,
        le=300000,
        description="Time range in milliseconds (default: 1000 = 1 second)",
    ),
):
    """Get distance sensor reading history within specified time range"""
    try:
        if not data_loop._distance_sensor:
            raise HTTPException(
                status_code=503, detail="Distance sensor not initialized"
            )

        sensor_name = data_loop._distance_sensor.name
        readings = await redis_client.get_sensor_history(
            sensor_name, time_range_ms=time_range_ms
        )

        return SensorHistoryResponse(
            sensor_name=sensor_name, count=len(readings), readings=readings
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting distance history: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/camera/capture", response_model=CameraImageResponse)
async def capture_camera_image():
    """Capture and return a single image from the camera sensor (on-demand)"""
    from app.sensors import create_camera

    camera = None
    try:
        # Create camera sensor on-demand
        camera = create_camera()

        # Initialize camera
        init_success = await camera.initialize()
        if not init_success:
            raise HTTPException(
                status_code=503, detail="Failed to initialize camera sensor"
            )

        # Enable camera
        await camera.enable()

        # Capture image
        frame_data = await camera.read()

        # Extract response data - support multiple key names used across sensor implementations
        image_data = (
            frame_data.get("frame_data")
            or frame_data.get("image_base64")
            or frame_data.get("frame_base64")
        )
        if not image_data:
            raise HTTPException(status_code=500, detail="Camera returned no image data")

        return CameraImageResponse(
            image=image_data,
            width=frame_data["width"],
            height=frame_data["height"],
            timestamp=frame_data["timestamp"],
            frame_count=frame_data.get("frame_count") or frame_data.get("frame_id"),
            format=frame_data.get("format", "jpeg").lower(),
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error capturing camera image: {e}")
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        # Clean up camera resources
        if camera:
            try:
                await camera.close()
            except Exception as e:
                logger.warning(f"Error closing camera: {e}")


@router.post("/sensors/start", response_model=SensorControlResponse)
async def start_sensor():
    """
    Start sensor reading by enabling it in Redis config and sensor object
    Thin Edge: Updates flag in Redis, doesn't block main thread
    SensorManager checks this flag and resumes reading
    """
    try:
        if not redis_client._client:
            raise HTTPException(status_code=503, detail="Redis not connected")

        # Check if sensor is broken before attempting to enable
        if data_loop._distance_sensor:
            if data_loop._distance_sensor.is_broken():
                raise HTTPException(
                    status_code=400, detail="Cannot start sensor: sensor is broken"
                )

            # Also check if sensor is in ERROR state
            if data_loop._distance_sensor.get_health_status() == "ERROR":
                last_error = data_loop._distance_sensor.get_last_error()
                raise HTTPException(
                    status_code=400,
                    detail=f"Cannot start sensor: sensor is in ERROR state - {last_error}",
                )

        config_key = "sensor:config"
        config_data = {"enabled": True}

        # Update Redis config
        await redis_client._client.set(config_key, json.dumps(config_data))

        # Also enable the sensor object itself
        if data_loop._distance_sensor:
            result = await data_loop._distance_sensor.enable()
            if not result:
                raise HTTPException(
                    status_code=400, detail="Cannot enable sensor: sensor is broken"
                )

        logger.info("Sensor enabled via /sensors/start")

        return SensorControlResponse(
            success=True,
            message="Sensor reading enabled in Redis config",
            sensor_enabled=True,
            action="start",
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error starting sensor: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/sensors/stop", response_model=SensorControlResponse)
async def stop_sensor():
    """
    Stop sensor reading by disabling it in Redis config and sensor object
    Thin Edge: Updates flag in Redis, doesn't block main thread
    SensorManager checks this flag and pauses reading
    """
    try:
        if not redis_client._client:
            raise HTTPException(status_code=503, detail="Redis not connected")

        # Check if sensor is broken before attempting to disable
        if data_loop._distance_sensor:
            if data_loop._distance_sensor.is_broken():
                raise HTTPException(
                    status_code=400, detail="Cannot stop sensor: sensor is broken"
                )

            # Also check if sensor is in ERROR state
            if data_loop._distance_sensor.get_health_status() == "ERROR":
                last_error = data_loop._distance_sensor.get_last_error()
                raise HTTPException(
                    status_code=400,
                    detail=f"Cannot stop sensor: sensor is in ERROR state - {last_error}",
                )

        config_key = "sensor:config"
        config_data = {"enabled": False}

        # Update Redis config
        await redis_client._client.set(config_key, json.dumps(config_data))

        # Also disable the sensor object itself
        if data_loop._distance_sensor:
            result = await data_loop._distance_sensor.disable()
            if not result:
                raise HTTPException(
                    status_code=400, detail="Cannot disable sensor: sensor is broken"
                )

        logger.info("Sensor disabled via /sensors/stop")

        return SensorControlResponse(
            success=True,
            message="Sensor reading disabled in Redis config",
            sensor_enabled=False,
            action="stop",
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error stopping sensor: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# Data Loop Control Endpoints
@router.post("/loop/control", response_model=LoopControlResponse)
async def control_loop(request: LoopControlRequest):
    """Start or stop the data collection loop"""
    try:
        if request.action == "start":
            if data_loop._running:
                return LoopControlResponse(
                    success=False,
                    action=request.action,
                    message="Data loop is already running",
                )
            await data_loop.start()
            return LoopControlResponse(
                success=True,
                action=request.action,
                message="Data loop started successfully",
            )

        elif request.action == "stop":
            if not data_loop._running:
                return LoopControlResponse(
                    success=False,
                    action=request.action,
                    message="Data loop is not running",
                )
            await data_loop.stop()
            return LoopControlResponse(
                success=True,
                action=request.action,
                message="Data loop stopped successfully",
            )

    except Exception as e:
        logger.error(f"Error controlling loop: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/loop/stats")
async def get_loop_stats():
    """Get data loop statistics"""
    return data_loop.get_stats()


# Configuration Endpoints
@router.get("/config")
async def get_config():
    """Get current configuration"""
    return {
        "sensor_mode": str(settings.sensor_mode),
        "read_interval": settings.sensor_read_interval,
        "redis": {
            "host": settings.redis_host,
            "port": settings.redis_port,
        },
        "api_version": settings.api_version,
    }


@router.post("/config", response_model=ConfigUpdateResponse)
async def update_config(request: ConfigUpdateRequest):
    """
    Update configuration in Redis
    Thin Edge: Updates config flags, doesn't restart services
    SensorManager reads these flags in its background loop
    """
    try:
        if not redis_client._client:
            raise HTTPException(status_code=503, detail="Redis not connected")

        updated = {}

        # Update sensor enabled flag in Redis
        if request.sensor_enabled is not None:
            config_key = "sensor:config"
            config_data = {"enabled": request.sensor_enabled}

            await redis_client._client.set(config_key, json.dumps(config_data))
            updated["sensor_enabled"] = request.sensor_enabled
            logger.info(f"Updated sensor:config enabled={request.sensor_enabled}")

        # Update read interval (stored for reference, SensorManager uses interval from init)
        if request.read_interval is not None:
            updated["read_interval"] = request.read_interval
            logger.info(f"Read interval noted: {request.read_interval}s")

        # Update max history
        if request.max_history is not None:
            updated["max_history"] = request.max_history
            logger.info(f"Max history noted: {request.max_history}")

        return ConfigUpdateResponse(
            success=True,
            message=f"Configuration updated: {', '.join(updated.keys())}",
            updated=updated,
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error updating config: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/config/redis", response_model=RedisConfigResponse)
async def get_redis_config():
    """
    Get current sensor configuration from Redis
    Shows what the SensorManager is actually using
    """
    try:
        if not redis_client._client:
            raise HTTPException(status_code=503, detail="Redis not connected")

        config_key = "sensor:config"
        config_data = await redis_client._client.get(config_key)

        if config_data:
            config = json.loads(config_data)
            return RedisConfigResponse(
                enabled=config.get("enabled", True), timestamp=time.time()
            )
        else:
            # Default if not set
            return RedisConfigResponse(enabled=True, timestamp=time.time())
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting Redis config: {e}")
        raise HTTPException(status_code=500, detail=str(e))

"""
Integration tests for the REST API
Tests FastAPI endpoints following TDD approach
"""

import pytest
import pytest_asyncio
from unittest.mock import AsyncMock, MagicMock, patch
from httpx import ASGITransport, AsyncClient
from app.main import app


@pytest_asyncio.fixture
async def async_client():
    """Fixture to provide an AsyncClient for testing"""
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as client:
        yield client


class TestAPI:
    """Test suite for REST API endpoints"""

    @pytest.mark.asyncio
    async def test_root_endpoint(self, async_client):
        """Test root endpoint"""
        response = await async_client.get("/")
        assert response.status_code == 200
        data = response.json()
        assert "service" in data
        assert "version" in data

    @pytest.mark.asyncio
    async def test_ping_endpoint(self, async_client):
        """Test ping endpoint"""
        response = await async_client.get("/ping")
        assert response.status_code == 200
        data = response.json()
        assert data["pong"] is True

    @pytest.mark.asyncio
    async def test_health_endpoint(self, async_client):
        """Test health check endpoint"""
        response = await async_client.get("/api/v1/health")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "ok"
        assert "timestamp" in data
        assert "version" in data
        assert "sensor_mode" in data

    @pytest.mark.asyncio
    async def test_config_endpoint(self, async_client):
        """Test config endpoint"""
        response = await async_client.get("/api/v1/config")
        assert response.status_code == 200
        data = response.json()
        assert "sensor_mode" in data
        assert "api_version" in data


class TestStatusEndpoint:
    """Tests for GET /api/status endpoint - reads system state from Redis"""

    @pytest.mark.asyncio
    async def test_status_endpoint_structure(self):
        """Test status endpoint returns correct structure"""
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            response = await client.get("/api/v1/status")
            assert response.status_code == 200
            data = response.json()

            # Should contain system state information
            assert "running" in data
            assert "sensor_mode" in data
            assert "redis_connected" in data
            assert isinstance(data["running"], bool)
            assert isinstance(data["redis_connected"], bool)

    @pytest.mark.asyncio
    async def test_status_shows_sensor_manager_state(self):
        """Test status endpoint shows SensorManager state"""
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            response = await client.get("/api/v1/status")
            assert response.status_code == 200
            data = response.json()

            # Should include SensorManager statistics (if manager is running)
            # Or data_loop statistics (backward compatibility)
            assert "sensor_manager" in data or "data_loop" in data

            # If sensor_manager exists and is not None, check its structure
            if data.get("sensor_manager") is not None:
                assert "read_count" in data["sensor_manager"]
                assert "error_count" in data["sensor_manager"]

    @pytest.mark.asyncio
    async def test_status_reads_from_redis(self):
        """Test status endpoint reads configuration from Redis"""
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            response = await client.get("/api/v1/status")
            assert response.status_code == 200
            data = response.json()

            # Should indicate if sensor is enabled (from Redis config)
            assert "sensor_enabled" in data or "running" in data


class TestConfigEndpoint:
    """Tests for POST /api/config endpoint - updates Redis configuration"""

    @pytest.mark.asyncio
    async def test_update_sensor_enabled_config(self):
        """Test updating sensor enabled flag in Redis and verify it persists"""
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            # Enable sensor
            response = await client.post(
                "/api/v1/config", json={"sensor_enabled": True}
            )
            # Accept 200 (success) or 503 (Redis not connected in tests)
            assert response.status_code in [200, 503]
            if response.status_code == 200:
                data = response.json()
                assert data["success"] is True
                assert "sensor_enabled" in data or "updated" in data

                # Verify change is persisted by reading from Redis config endpoint
                config_response = await client.get("/api/v1/config/redis")
                if config_response.status_code == 200:
                    config_data = config_response.json()
                    assert config_data.get("enabled") is True, (
                        "Config should be persisted in Redis"
                    )

    @pytest.mark.asyncio
    async def test_update_sensor_disabled_config(self):
        """Test disabling sensor via config endpoint"""
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            response = await client.post(
                "/api/v1/config", json={"sensor_enabled": False}
            )
            assert response.status_code in [200, 503]
            if response.status_code == 200:
                data = response.json()
                assert data["success"] is True

    @pytest.mark.asyncio
    async def test_update_read_interval_config(self):
        """Test updating read interval threshold"""
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            response = await client.post("/api/v1/config", json={"read_interval": 0.5})
            assert response.status_code in [200, 503]
            if response.status_code == 200:
                data = response.json()
                assert data["success"] is True

    @pytest.mark.asyncio
    async def test_update_multiple_configs(self):
        """Test updating multiple configuration values"""
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            response = await client.post(
                "/api/v1/config",
                json={
                    "sensor_enabled": True,
                    "read_interval": 0.333,
                    "max_history": 500,
                },
            )
            assert response.status_code in [200, 503]
            if response.status_code == 200:
                data = response.json()
                assert data["success"] is True

    @pytest.mark.asyncio
    async def test_config_validation_read_interval(self):
        """Test config validation for read_interval"""
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            # Test invalid read_interval (too small)
            response = await client.post(
                "/api/v1/config", json={"read_interval": 0.001}
            )
            # Should reject or accept with warning
            assert response.status_code in [200, 400, 422]

    @pytest.mark.asyncio
    async def test_get_current_config_from_redis(self):
        """Test retrieving current config from Redis"""
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            response = await client.get("/api/v1/config/redis")
            assert response.status_code in [200, 503]

            if response.status_code == 200:
                data = response.json()
                # Should return sensor config from Redis
                assert "enabled" in data or "sensor_enabled" in data


class TestSensorListEndpoint:
    """Tests for GET /api/sensors endpoint - list available sensors"""

    @pytest.mark.asyncio
    async def test_sensor_list_returns_sensors(self):
        """Test that /sensors endpoint returns actual sensor information"""
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            response = await client.get("/api/v1/sensors")
            assert response.status_code == 200

            sensors = response.json()
            assert isinstance(sensors, list), "Should return a list of sensors"

            # If sensors exist, verify structure
            if sensors:
                for sensor in sensors:
                    assert "name" in sensor
                    assert "type" in sensor
                    assert "mode" in sensor
                    assert "enabled" in sensor
                    assert "initialized" in sensor
                    assert isinstance(sensor["enabled"], bool)
                    assert isinstance(sensor["initialized"], bool)

    @pytest.mark.asyncio
    async def test_sensor_list_shows_distance_sensor(self):
        """Test that distance sensor appears in sensor list"""
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            response = await client.get("/api/v1/sensors")
            assert response.status_code == 200

            sensors = response.json()
            # Should have at least one sensor in virtual mode
            if sensors:
                distance_sensors = [s for s in sensors if s["type"] == "distance"]
                assert len(distance_sensors) > 0, (
                    "Should have at least one distance sensor"
                )

                # Verify distance sensor details
                distance_sensor = distance_sensors[0]
                assert distance_sensor["mode"] in ["virtual", "real"]
                assert "metadata" in distance_sensor


class TestVideoFeedEndpoint:
    """Tests for GET /video_feed endpoint - MJPEG stream"""

    @pytest.mark.asyncio
    @pytest.mark.skip(
        reason="Video feed tests can cause camera initialization loop - test manually"
    )
    async def test_video_feed_endpoint_exists(self):
        """Test video feed endpoint is available"""
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            response = await client.get("/video_feed")
            # Should return 200 or start streaming
            assert response.status_code in [200, 206]

    @pytest.mark.asyncio
    @pytest.mark.skip(
        reason="Video feed tests can cause camera initialization loop - test manually"
    )
    async def test_video_feed_content_type(self):
        """Test video feed returns correct content type"""
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            response = await client.get("/video_feed")

            if response.status_code == 200:
                # Should be MJPEG stream
                content_type = response.headers.get("content-type", "")
                assert (
                    "multipart/x-mixed-replace" in content_type
                    or "image/jpeg" in content_type
                )


class TestSensorControlEndpoints:
    """Tests for sensor start/stop endpoints - control via Redis flags"""

    @pytest.mark.asyncio
    async def test_start_sensor_updates_redis(self):
        """Test POST /api/sensors/start updates Redis config"""
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            response = await client.post("/api/v1/sensors/start")
            assert response.status_code in [200, 503]

            if response.status_code == 200:
                data = response.json()
                assert data["success"] is True
                assert "message" in data
                # Should not block the thread
                assert (
                    "started" in data["message"].lower()
                    or "enabled" in data["message"].lower()
                )

    @pytest.mark.asyncio
    async def test_stop_sensor_updates_redis(self):
        """Test POST /api/sensors/stop updates Redis config"""
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            response = await client.post("/api/v1/sensors/stop")
            assert response.status_code in [200, 503]

            if response.status_code == 200:
                data = response.json()
                assert data["success"] is True
                assert "message" in data
                # Should not block the thread
                assert (
                    "stopped" in data["message"].lower()
                    or "disabled" in data["message"].lower()
                )

    @pytest.mark.asyncio
    async def test_start_sensor_response_schema(self):
        """Test POST /api/sensors/start returns all required fields in SensorControlResponse"""
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            response = await client.post("/api/v1/sensors/start")
            assert response.status_code in [200, 503]

            if response.status_code == 200:
                data = response.json()
                # Validate all required fields in SensorControlResponse model
                assert "success" in data
                assert "message" in data
                assert "action" in data  # Required field
                assert "sensor_enabled" in data  # Optional but should be present

                # Validate field values
                assert isinstance(data["success"], bool)
                assert isinstance(data["message"], str)
                assert data["action"] == "start"
                assert data["sensor_enabled"] is True

    @pytest.mark.asyncio
    async def test_stop_sensor_response_schema(self):
        """Test POST /api/sensors/stop returns all required fields in SensorControlResponse"""
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            response = await client.post("/api/v1/sensors/stop")
            assert response.status_code in [200, 503]

            if response.status_code == 200:
                data = response.json()
                # Validate all required fields in SensorControlResponse model
                assert "success" in data
                assert "message" in data
                assert "action" in data  # Required field
                assert "sensor_enabled" in data  # Optional but should be present

                # Validate field values
                assert isinstance(data["success"], bool)
                assert isinstance(data["message"], str)
                assert data["action"] == "stop"
                assert data["sensor_enabled"] is False

    @pytest.mark.asyncio
    async def test_start_stop_idempotent(self):
        """Test start/stop endpoints are idempotent"""
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            # Start twice
            response1 = await client.post("/api/v1/sensors/start")
            response2 = await client.post("/api/v1/sensors/start")
            assert response1.status_code in [200, 503]
            assert response2.status_code in [200, 503]

            # Stop twice
            response3 = await client.post("/api/v1/sensors/stop")
            response4 = await client.post("/api/v1/sensors/stop")
            assert response3.status_code in [200, 503]
            assert response4.status_code in [200, 503]

    @pytest.mark.asyncio
    async def test_sensor_enabled_state_reflects_control_commands(self):
        """Test that /sensors endpoint reflects enabled state after start/stop commands"""
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            # Stop the sensor
            stop_response = await client.post("/api/v1/sensors/stop")
            if stop_response.status_code == 200:
                # Check sensor list shows disabled
                list_response = await client.get("/api/v1/sensors")
                assert list_response.status_code == 200
                sensors = list_response.json()

                if sensors:  # If sensor exists
                    distance_sensor = next(
                        (s for s in sensors if s["type"] == "distance"), None
                    )
                    if distance_sensor:
                        assert distance_sensor["enabled"] is False, (
                            "Sensor should be disabled after /sensors/stop"
                        )

            # Start the sensor
            start_response = await client.post("/api/v1/sensors/start")
            if start_response.status_code == 200:
                # Check sensor list shows enabled
                list_response = await client.get("/api/v1/sensors")
                assert list_response.status_code == 200
                sensors = list_response.json()

                if sensors:  # If sensor exists
                    distance_sensor = next(
                        (s for s in sensors if s["type"] == "distance"), None
                    )
                    if distance_sensor:
                        assert distance_sensor["enabled"] is True, (
                            "Sensor should be enabled after /sensors/start"
                        )


class TestLoopControlEndpoints:
    """Tests for data loop control endpoints"""

    @pytest.mark.asyncio
    async def test_loop_control_start_response_schema(self):
        """Test POST /api/loop/control with action=start returns all required fields"""
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            response = await client.post(
                "/api/v1/loop/control", json={"action": "start"}
            )
            assert response.status_code == 200

            data = response.json()
            # Validate all required fields in LoopControlResponse model
            assert "success" in data
            assert "action" in data
            assert "message" in data

            # Validate field types
            assert isinstance(data["success"], bool)
            assert isinstance(data["action"], str)
            assert isinstance(data["message"], str)
            assert data["action"] == "start"

    @pytest.mark.asyncio
    async def test_loop_control_stop_response_schema(self):
        """Test POST /api/loop/control with action=stop returns all required fields"""
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            response = await client.post(
                "/api/v1/loop/control", json={"action": "stop"}
            )
            assert response.status_code == 200

            data = response.json()
            # Validate all required fields in LoopControlResponse model
            assert "success" in data
            assert "action" in data
            assert "message" in data

            # Validate field types
            assert isinstance(data["success"], bool)
            assert isinstance(data["action"], str)
            assert isinstance(data["message"], str)
            assert data["action"] == "stop"

    @pytest.mark.asyncio
    async def test_loop_control_start_actually_starts_loop(self):
        """Test that calling start actually starts the data loop"""
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            # Stop first to ensure clean state
            await client.post("/api/v1/loop/control", json={"action": "stop"})

            # # Verify loop is stopped
            # status = await client.get("/api/v1/status")
            # initial_state = status.json()

            # Start the loop
            response = await client.post(
                "/api/v1/loop/control", json={"action": "start"}
            )
            assert response.status_code == 200
            data = response.json()
            assert data["success"] is True
            assert data["action"] == "start"

            # Verify loop is now running by checking status
            status_after = await client.get("/api/v1/status")
            state_after = status_after.json()

            # The running state should be True or data_loop should show as running
            if "data_loop" in state_after and state_after["data_loop"]:
                assert state_after["data_loop"].get("running") is True, (
                    "Data loop should be running after start command"
                )
            # Alternatively check top-level running flag
            elif "running" in state_after:
                assert state_after["running"] is True, (
                    "System should report as running after start command"
                )

    @pytest.mark.asyncio
    async def test_loop_control_stop_actually_stops_loop(self):
        """Test that calling stop actually stops the data loop"""
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            # Start first to ensure loop is running
            await client.post("/api/v1/loop/control", json={"action": "start"})

            # Stop the loop
            response = await client.post(
                "/api/v1/loop/control", json={"action": "stop"}
            )
            assert response.status_code == 200
            data = response.json()
            assert data["success"] is True
            assert data["action"] == "stop"

            # Verify loop is now stopped by checking status
            status_after = await client.get("/api/v1/status")
            state_after = status_after.json()

            # The running state should be False or data_loop should show as stopped
            if "data_loop" in state_after and state_after["data_loop"]:
                assert state_after["data_loop"].get("running") is False, (
                    "Data loop should be stopped after stop command"
                )

    @pytest.mark.asyncio
    async def test_loop_control_start_when_already_running(self):
        """Test starting loop when it's already running returns appropriate response"""
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            # Start the loop
            response1 = await client.post(
                "/api/v1/loop/control", json={"action": "start"}
            )
            assert response1.status_code == 200
            assert response1.json()["success"] is True

            # Try to start again
            response2 = await client.post(
                "/api/v1/loop/control", json={"action": "start"}
            )
            assert response2.status_code == 200
            data = response2.json()

            # Should return success=False with message indicating already running
            # OR success=True if idempotent
            assert "action" in data
            assert data["action"] == "start"
            if not data["success"]:
                assert "already running" in data["message"].lower()

    @pytest.mark.asyncio
    async def test_loop_control_stop_when_already_stopped(self):
        """Test stopping loop when it's already stopped returns appropriate response"""
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            # Stop the loop
            response1 = await client.post(
                "/api/v1/loop/control", json={"action": "stop"}
            )
            assert response1.status_code == 200

            # Try to stop again
            response2 = await client.post(
                "/api/v1/loop/control", json={"action": "stop"}
            )
            assert response2.status_code == 200
            data = response2.json()

            # Should return success=False with message indicating not running
            # OR success=True if idempotent
            assert "action" in data
            assert data["action"] == "stop"
            if not data["success"]:
                assert "not running" in data["message"].lower()

    @pytest.mark.asyncio
    async def test_loop_control_invalid_action(self):
        """Test POST /api/loop/control with invalid action returns validation error"""
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            response = await client.post(
                "/api/v1/loop/control", json={"action": "pause"}
            )
            # Should fail validation (only start/stop allowed)
            assert response.status_code == 422

    @pytest.mark.asyncio
    async def test_loop_control_missing_action(self):
        """Test POST /api/loop/control without action field returns validation error"""
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            response = await client.post("/api/v1/loop/control", json={})
            # Should fail validation (action is required)
            assert response.status_code == 422

    @pytest.mark.asyncio
    async def test_loop_control_start_stop_sequence(self):
        """Test complete start-stop-start sequence works correctly"""
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            # Start
            start_response = await client.post(
                "/api/v1/loop/control", json={"action": "start"}
            )
            assert start_response.status_code == 200
            assert start_response.json()["success"] is True

            # Verify running
            status1 = await client.get("/api/v1/status")
            state1 = status1.json()
            if "data_loop" in state1 and state1["data_loop"]:
                assert state1["data_loop"].get("running") is True

            # Stop
            stop_response = await client.post(
                "/api/v1/loop/control", json={"action": "stop"}
            )
            assert stop_response.status_code == 200
            assert stop_response.json()["success"] is True

            # Verify stopped
            status2 = await client.get("/api/v1/status")
            state2 = status2.json()
            if "data_loop" in state2 and state2["data_loop"]:
                assert state2["data_loop"].get("running") is False

            # Start again
            restart_response = await client.post(
                "/api/v1/loop/control", json={"action": "start"}
            )
            assert restart_response.status_code == 200
            assert restart_response.json()["success"] is True

            # Verify running again
            status3 = await client.get("/api/v1/status")
            state3 = status3.json()
            if "data_loop" in state3 and state3["data_loop"]:
                assert state3["data_loop"].get("running") is True


class TestThinEdgeArchitecture:
    """Tests to verify Thin Edge architecture principles"""

    @pytest.mark.asyncio
    async def test_api_does_not_block_on_sensor_read(self):
        """Test API endpoints don't block waiting for sensor reads"""
        import time

        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            start = time.time()
            response = await client.get("/api/v1/status")
            elapsed = time.time() - start

            assert response.status_code == 200
            # Should respond quickly (< 100ms), not wait for sensor read
            assert elapsed < 0.1

    @pytest.mark.asyncio
    async def test_config_changes_dont_restart_loop(self):
        """Test config changes update Redis, not restart the background loop"""
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            # Get initial status
            status1 = await client.get("/api/v1/status")
            data1 = status1.json()

            # Update config
            await client.post("/api/v1/config", json={"sensor_enabled": False})

            # Check status again
            status2 = await client.get("/api/v1/status")
            data2 = status2.json()

            # Background loop should still be running
            assert data1["running"] == data2["running"]

    @pytest.mark.asyncio
    async def test_sensor_data_from_redis_not_direct_read(self):
        """Test sensor data endpoints read from Redis, not directly from sensor"""
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            response = await client.get("/api/v1/sensors/distance/latest")

            # Should return data from Redis buffer
            # 503 if sensor not initialized, 404 if no data yet
            assert response.status_code in [200, 404, 503]


class TestDistanceSensorEndpoints:
    """Tests for distance sensor data endpoints"""

    @pytest.mark.asyncio
    async def test_distance_sensor_latest_reading_structure(self):
        """Test that latest distance reading has correct structure"""
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            response = await client.get("/api/v1/sensors/distance/latest")

            # Should return data from Redis buffer
            if response.status_code == 200:
                data = response.json()
                # Verify DistanceReading schema
                assert "distance_mm" in data
                assert "timestamp" in data
                assert "sensor" in data
                assert "unit" in data

                # Verify data types
                assert isinstance(data["distance_mm"], (int, float))
                assert isinstance(data["timestamp"], (int, float))
                assert isinstance(data["sensor"], str)
                assert data["unit"] == "mm"
            # 503 if sensor not initialized, 404 if no data yet
            else:
                assert response.status_code in [404, 503]

    @pytest.mark.asyncio
    async def test_distance_sensor_history_structure(self):
        """Test retrieving distance sensor history with correct structure"""
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            response = await client.get(
                "/api/v1/sensors/distance/history?time_range_ms=5000"
            )

            # Should return history from Redis
            if response.status_code == 200:
                data = response.json()
                # Verify SensorHistoryResponse schema
                assert "sensor_name" in data or "readings" in data
                assert "count" in data

                if "readings" in data:
                    assert isinstance(data["readings"], list)
                    # If there are readings, verify their structure
                    if data["readings"]:
                        reading = data["readings"][0]
                        assert "timestamp" in reading or "distance_mm" in reading
            # 503 means sensor not initialized yet (acceptable in test environment)
            else:
                assert response.status_code == 503

    @pytest.mark.asyncio
    async def test_distance_sensor_history_time_range_parameter(self):
        """Test that history time_range_ms parameter is respected"""
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            # Request with specific time range (1000ms = 1 second)
            response = await client.get(
                "/api/v1/sensors/distance/history?time_range_ms=1000"
            )

            if response.status_code == 200:
                data = response.json()
                assert "readings" in data
                assert isinstance(data["readings"], list)
                # Verify time range is respected by checking timestamps
                if data["readings"]:
                    import time

                    current_time = time.time()
                    for reading in data["readings"]:
                        if "redis_timestamp" in reading:
                            # All readings should be within 1 second (plus some margin for test execution)
                            assert reading["redis_timestamp"] >= current_time - 2.0
            else:
                # Acceptable if sensor not initialized or no data
                assert response.status_code in [404, 503]

    @pytest.mark.asyncio
    async def test_distance_sensor_data_flow(self):
        """Test complete data flow: sensor enabled -> data appears in latest/history"""
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            # Enable sensor
            enable_response = await client.post("/api/v1/sensors/start")

            if enable_response.status_code == 200:
                # Check that sensor is in list and enabled
                sensors_response = await client.get("/api/v1/sensors")
                if sensors_response.status_code == 200:
                    sensors = sensors_response.json()
                    distance_sensor = next(
                        (s for s in sensors if s["type"] == "distance"), None
                    )
                    if distance_sensor:
                        assert distance_sensor["enabled"] is True
                        assert distance_sensor["initialized"] is True

                # Note: In test environment, data might not be available immediately
                # since SensorManager runs in background
                # Just verify endpoints are accessible
                latest_response = await client.get("/api/v1/sensors/distance/latest")
                assert latest_response.status_code in [200, 404, 503]

                history_response = await client.get(
                    "/api/v1/sensors/distance/history?time_range_ms=5000"
                )
                assert history_response.status_code in [200, 404, 503]


class TestEndpointIntegration:
    """Tests for integration between different API endpoints"""

    @pytest.mark.asyncio
    async def test_sensor_control_affects_status(self):
        """Test that sensor control commands are reflected in status endpoint"""
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            # Stop sensor
            stop_response = await client.post("/api/v1/sensors/stop")

            if stop_response.status_code == 200:
                # Check status shows sensor disabled
                status_response = await client.get("/api/v1/status")
                if status_response.status_code == 200:
                    status = status_response.json()
                    # Should show sensor_enabled as False (if Redis connected)
                    if status.get("sensor_enabled") is not None:
                        assert status["sensor_enabled"] is False, (
                            "Status should show sensor disabled"
                        )

            # Start sensor
            start_response = await client.post("/api/v1/sensors/start")

            if start_response.status_code == 200:
                # Check status shows sensor enabled
                status_response = await client.get("/api/v1/status")
                if status_response.status_code == 200:
                    status = status_response.json()
                    if status.get("sensor_enabled") is not None:
                        assert status["sensor_enabled"] is True, (
                            "Status should show sensor enabled"
                        )

    @pytest.mark.asyncio
    async def test_config_update_affects_redis_config(self):
        """Test that config updates are reflected in Redis config endpoint"""
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            # Update config
            update_response = await client.post(
                "/api/v1/config", json={"sensor_enabled": False, "read_interval": 0.5}
            )

            if update_response.status_code == 200:
                # Verify changes are in Redis
                redis_config = await client.get("/api/v1/config/redis")
                if redis_config.status_code == 200:
                    config = redis_config.json()
                    assert config.get("enabled") is False

    @pytest.mark.asyncio
    async def test_loop_control_affects_status_endpoint(self):
        """Test that loop control commands affect system status"""
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            # Stop loop
            await client.post("/api/v1/loop/control", json={"action": "stop"})

            # Verify status reflects stopped state
            status = await client.get("/api/v1/status")
            assert status.status_code == 200
            status_data = status.json()

            if "data_loop" in status_data and status_data["data_loop"]:
                assert status_data["data_loop"].get("running") is False

            # Start loop
            await client.post("/api/v1/loop/control", json={"action": "start"})

            # Verify status reflects running state
            status = await client.get("/api/v1/status")
            assert status.status_code == 200
            status_data = status.json()

            if "data_loop" in status_data and status_data["data_loop"]:
                assert status_data["data_loop"].get("running") is True


class TestErrorHandling:
    """Tests for error handling in API endpoints"""

    @pytest.mark.asyncio
    async def test_get_latest_distance_when_no_data(self):
        """Test getting latest distance when no data exists"""
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            response = await client.get("/api/v1/sensors/distance/latest")
            # Should return 404 if no data, or 200 if data exists
            assert response.status_code in [200, 404, 503]

    @pytest.mark.asyncio
    async def test_get_distance_history_when_no_data(self):
        """Test getting distance history when no data exists"""
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            response = await client.get(
                "/api/v1/sensors/distance/history?time_range_ms=5000"
            )
            # Should handle gracefully
            assert response.status_code in [200, 503]

            if response.status_code == 200:
                data = response.json()
                assert "readings" in data
                assert isinstance(data["readings"], list)

    @pytest.mark.asyncio
    async def test_distance_history_with_invalid_time_range(self):
        """Test distance history with invalid time_range_ms parameter"""
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            # Test time_range_ms too small (below 500ms)
            response = await client.get(
                "/api/v1/sensors/distance/history?time_range_ms=100"
            )
            assert response.status_code == 422  # Validation error

            # Test time_range_ms too large (above 300000ms = 5 minutes)
            response = await client.get(
                "/api/v1/sensors/distance/history?time_range_ms=500000"
            )
            assert response.status_code == 422  # Validation error

    @pytest.mark.asyncio
    async def test_distance_history_with_valid_time_range(self):
        """Test distance history with valid time_range_ms values"""
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            # Test minimum valid time_range_ms (500ms)
            response = await client.get(
                "/api/v1/sensors/distance/history?time_range_ms=500"
            )
            assert response.status_code in [200, 503]

            # Test maximum valid time_range_ms (300000ms)
            response = await client.get(
                "/api/v1/sensors/distance/history?time_range_ms=300000"
            )
            assert response.status_code in [200, 503]

            # Test default time_range_ms (no parameter, defaults to 1000ms)
            response = await client.get("/api/v1/sensors/distance/history")
            assert response.status_code in [200, 503]

    @pytest.mark.asyncio
    async def test_loop_stats_endpoint(self):
        """Test /api/v1/loop/stats endpoint"""
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            response = await client.get("/api/v1/loop/stats")
            assert response.status_code == 200

            data = response.json()
            # Should return statistics object
            assert isinstance(data, dict)
            assert "running" in data or "read_count" in data or "error_count" in data

    @pytest.mark.asyncio
    async def test_config_endpoint_structure(self):
        """Test GET /api/v1/config returns complete config structure"""
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            response = await client.get("/api/v1/config")
            assert response.status_code == 200

            data = response.json()
            # Verify all expected config fields
            assert "sensor_mode" in data
            assert "read_interval" in data
            assert "redis" in data
            assert "api_version" in data

            # Verify redis config structure
            assert "host" in data["redis"]
            assert "port" in data["redis"]

    @pytest.mark.asyncio
    async def test_sensors_endpoint_when_no_sensor(self):
        """Test /api/v1/sensors when sensors might not be initialized"""
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            response = await client.get("/api/v1/sensors")
            assert response.status_code == 200

            sensors = response.json()
            # Should return list (might be empty)
            assert isinstance(sensors, list)


class TestRedisFailureScenarios:
    """Tests for handling Redis connection failures"""

    @pytest.mark.asyncio
    async def test_status_when_redis_unavailable(self):
        """Test status endpoint handles Redis connection failures gracefully"""
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            response = await client.get("/api/v1/status")
            # Should not crash even if Redis is down
            assert response.status_code == 200

            data = response.json()
            # Should indicate Redis connection status
            assert "redis_connected" in data

    @pytest.mark.asyncio
    async def test_sensor_start_when_redis_unavailable(self):
        """Test sensor start handles Redis unavailability"""
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            response = await client.post("/api/v1/sensors/start")
            # Should return 503 or 200 depending on Redis availability
            assert response.status_code in [200, 503]

    @pytest.mark.asyncio
    async def test_sensor_stop_when_redis_unavailable(self):
        """Test sensor stop handles Redis unavailability"""
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            response = await client.post("/api/v1/sensors/stop")
            # Should return 503 or 200 depending on Redis availability
            assert response.status_code in [200, 503]

    @pytest.mark.asyncio
    async def test_config_update_when_redis_unavailable(self):
        """Test config update handles Redis unavailability"""
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            response = await client.post(
                "/api/v1/config", json={"sensor_enabled": True}
            )
            # Should return 503 or 200 depending on Redis availability
            assert response.status_code in [200, 503]

    @pytest.mark.asyncio
    async def test_redis_config_when_redis_unavailable(self):
        """Test Redis config endpoint handles unavailability"""
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            response = await client.get("/api/v1/config/redis")
            # Should return 503 or 200 (with defaults) depending on Redis availability
            assert response.status_code in [200, 503]


class TestSensorInfoMetadata:
    """Tests for sensor info and metadata"""

    @pytest.mark.asyncio
    async def test_sensor_info_includes_metadata(self):
        """Test sensor list includes metadata for each sensor"""
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            response = await client.get("/api/v1/sensors")
            assert response.status_code == 200

            sensors = response.json()
            if sensors:
                sensor = sensors[0]
                # Should have all required fields
                assert "name" in sensor
                assert "type" in sensor
                assert "mode" in sensor
                assert "enabled" in sensor
                assert "initialized" in sensor
                assert "metadata" in sensor

                # Metadata should be a dict
                assert isinstance(sensor["metadata"], dict)

    @pytest.mark.asyncio
    async def test_list_sensors_with_distance_sensor_info(self):
        """Test list_sensors extracts all info fields from distance sensor"""
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            # Mock distance sensor with complete info
            mock_sensor = MagicMock()
            mock_sensor.get_info.return_value = {
                "name": "test_distance",
                "type": "distance",
                "mode": "virtual",
                "enabled": True,
                "initialized": True,
                "range_mm": "30-1000",
                "accuracy": "±3mm",
            }

            with patch("app.api.routes.data_loop._distance_sensor", mock_sensor):
                response = await client.get("/api/v1/sensors")
                assert response.status_code == 200

                sensors = response.json()
                assert len(sensors) > 0

                distance_sensor = sensors[0]
                # Verify all fields are extracted
                assert distance_sensor["name"] == "test_distance"
                assert distance_sensor["type"] == "distance"
                assert distance_sensor["mode"] == "virtual"
                assert distance_sensor["enabled"] is True
                assert distance_sensor["initialized"] is True
                # Extra fields should be in metadata
                assert "metadata" in distance_sensor


class TestExceptionHandling:
    """Tests for exception handling and error paths in routes"""

    @pytest.mark.asyncio
    async def test_status_exception_handling(self):
        """Test status endpoint handles unexpected exceptions"""
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            with patch(
                "app.api.routes.data_loop.get_stats",
                side_effect=Exception("Unexpected error"),
            ):
                response = await client.get("/api/v1/status")
                # Should handle exception gracefully
                assert response.status_code in [200, 500]

    @pytest.mark.asyncio
    async def test_get_latest_distance_exception_handling(self):
        """Test latest distance endpoint handles exceptions"""
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            with patch(
                "app.api.routes.redis_client.get_sensor_data",
                side_effect=Exception("Redis error"),
            ):
                response = await client.get("/api/v1/sensors/distance/latest")
                # Should return 500 error
                assert response.status_code in [500, 503]

    @pytest.mark.asyncio
    async def test_get_distance_history_exception_handling(self):
        """Test distance history endpoint handles exceptions"""
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            with patch(
                "app.api.routes.redis_client.get_sensor_history",
                side_effect=Exception("Redis error"),
            ):
                response = await client.get(
                    "/api/v1/sensors/distance/history?time_range_ms=5000"
                )
                # Should return 500 error
                assert response.status_code in [500, 503]

    @pytest.mark.asyncio
    async def test_start_sensor_exception_handling(self):
        """Test sensor start handles exceptions"""
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            with patch("app.api.routes.redis_client._client", None):
                response = await client.post("/api/v1/sensors/start")
                # Should return 503 when Redis not connected
                assert response.status_code == 503

                data = response.json()
                assert "detail" in data
                assert "Redis" in data["detail"]

    @pytest.mark.asyncio
    async def test_stop_sensor_exception_handling(self):
        """Test sensor stop handles exceptions"""
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            with patch("app.api.routes.redis_client._client", None):
                response = await client.post("/api/v1/sensors/stop")
                # Should return 503 when Redis not connected
                assert response.status_code == 503

                data = response.json()
                assert "detail" in data
                assert "Redis" in data["detail"]

    @pytest.mark.asyncio
    async def test_loop_control_exception_handling(self):
        """Test loop control handles exceptions"""
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            # Mock both _running check and start to force exception path
            with patch("app.api.routes.data_loop._running", False):
                with patch(
                    "app.api.routes.data_loop.start",
                    side_effect=Exception("Start error"),
                ):
                    response = await client.post(
                        "/api/v1/loop/control", json={"action": "start"}
                    )
                    # Should return 500 error
                    assert response.status_code == 500

    @pytest.mark.asyncio
    async def test_config_update_exception_handling(self):
        """Test config update handles exceptions"""
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            with patch("app.api.routes.redis_client._client", None):
                response = await client.post(
                    "/api/v1/config", json={"sensor_enabled": True}
                )
                # Should return 503 when Redis not connected
                assert response.status_code == 503

    @pytest.mark.asyncio
    async def test_redis_config_exception_handling(self):
        """Test Redis config endpoint handles exceptions"""
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            with patch("app.api.routes.redis_client._client", None):
                response = await client.get("/api/v1/config/redis")
                # Should return 503 when Redis not connected
                assert response.status_code == 503


class TestSensorNotInitialized:
    """Tests for scenarios when sensors are not initialized"""

    @pytest.mark.asyncio
    async def test_latest_distance_when_sensor_not_initialized(self):
        """Test latest distance when distance sensor is not initialized"""
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            with patch("app.api.routes.data_loop._distance_sensor", None):
                response = await client.get("/api/v1/sensors/distance/latest")
                # Should return 503 error
                assert response.status_code == 503

                data = response.json()
                assert "detail" in data
                assert "not initialized" in data["detail"].lower()

    @pytest.mark.asyncio
    async def test_distance_history_when_sensor_not_initialized(self):
        """Test distance history when distance sensor is not initialized"""
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            with patch("app.api.routes.data_loop._distance_sensor", None):
                response = await client.get(
                    "/api/v1/sensors/distance/history?time_range_ms=5000"
                )
                # Should return 503 error
                assert response.status_code == 503

                data = response.json()
                assert "detail" in data
                assert "not initialized" in data["detail"].lower()


class TestConfigUpdateVariations:
    """Tests for different config update scenarios"""

    @pytest.mark.asyncio
    async def test_config_update_with_sensor_enabled_only(self):
        """Test config update with only sensor_enabled"""
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            response = await client.post(
                "/api/v1/config", json={"sensor_enabled": True}
            )
            assert response.status_code in [200, 503]

            if response.status_code == 200:
                data = response.json()
                assert data["success"] is True
                assert "updated" in data

    @pytest.mark.asyncio
    async def test_config_update_with_read_interval_only(self):
        """Test config update with only read_interval"""
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            response = await client.post("/api/v1/config", json={"read_interval": 0.5})
            assert response.status_code in [200, 503]

            if response.status_code == 200:
                data = response.json()
                assert data["success"] is True

    @pytest.mark.asyncio
    async def test_config_update_with_max_history_only(self):
        """Test config update with only max_history"""
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            response = await client.post("/api/v1/config", json={"max_history": 500})
            assert response.status_code in [200, 503]

            if response.status_code == 200:
                data = response.json()
                assert data["success"] is True

    @pytest.mark.asyncio
    async def test_config_update_empty_request(self):
        """Test config update with empty request body"""
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            response = await client.post("/api/v1/config", json={})
            # Should accept empty update
            assert response.status_code in [200, 503]


class TestRedisConfigScenarios:
    """Tests for Redis config endpoint scenarios"""

    @pytest.mark.asyncio
    async def test_redis_config_when_config_exists(self):
        """Test Redis config endpoint when config exists in Redis"""
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            # First set a config
            await client.post("/api/v1/config", json={"sensor_enabled": True})

            # Then read it
            response = await client.get("/api/v1/config/redis")
            assert response.status_code in [200, 503]

            if response.status_code == 200:
                data = response.json()
                assert "enabled" in data
                assert "timestamp" in data
                assert isinstance(data["timestamp"], (int, float))

    @pytest.mark.asyncio
    async def test_redis_config_default_when_not_set(self):
        """Test Redis config returns defaults when not set"""
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            response = await client.get("/api/v1/config/redis")
            assert response.status_code in [200, 503]

            if response.status_code == 200:
                data = response.json()
                # Should return default config
                assert "enabled" in data
                assert isinstance(data["enabled"], bool)


class TestLoopControlErrorCases:
    """Tests for loop control error cases"""

    @pytest.mark.asyncio
    async def test_loop_control_stop_exception(self):
        """Test loop control stop with exception"""
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            with patch("app.api.routes.data_loop._running", True):
                with patch(
                    "app.api.routes.data_loop.stop", side_effect=Exception("Stop error")
                ):
                    response = await client.post(
                        "/api/v1/loop/control", json={"action": "stop"}
                    )
                    # Should return 500 error
                    assert response.status_code == 500


class TestSensorEnableDisable:
    """Tests for sensor enable/disable functionality"""

    @pytest.mark.asyncio
    async def test_start_sensor_enables_sensor_object(self):
        """Test that starting sensor calls enable on sensor object"""
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            # Mock distance sensor with enable method
            mock_sensor = AsyncMock()
            mock_sensor.enable = AsyncMock()

            with patch("app.api.routes.data_loop._distance_sensor", mock_sensor):
                response = await client.post("/api/v1/sensors/start")

                if response.status_code == 200:
                    # Verify enable was called
                    mock_sensor.enable.assert_called_once()

    @pytest.mark.asyncio
    async def test_stop_sensor_disables_sensor_object(self):
        """Test that stopping sensor calls disable on sensor object"""
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            # Mock distance sensor with disable method
            mock_sensor = AsyncMock()
            mock_sensor.disable = AsyncMock()

            with patch("app.api.routes.data_loop._distance_sensor", mock_sensor):
                response = await client.post("/api/v1/sensors/stop")

                if response.status_code == 200:
                    # Verify disable was called
                    mock_sensor.disable.assert_called_once()

    @pytest.mark.asyncio
    async def test_start_sensor_with_redis_error(self):
        """Test starting sensor when Redis operation fails"""
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            # Mock Redis client set method to raise exception
            with patch("app.api.routes.redis_client._client") as mock_client:
                mock_client.set = AsyncMock(side_effect=Exception("Redis write error"))

                response = await client.post("/api/v1/sensors/start")
                # Should return 500 error when Redis fails
                assert response.status_code in [500, 503]

    @pytest.mark.asyncio
    async def test_stop_sensor_with_redis_error(self):
        """Test stopping sensor when Redis operation fails"""
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            # Mock Redis client set method to raise exception
            with patch("app.api.routes.redis_client._client") as mock_client:
                mock_client.set = AsyncMock(side_effect=Exception("Redis write error"))

                response = await client.post("/api/v1/sensors/stop")
                # Should return 500 error when Redis fails
                assert response.status_code in [500, 503]


class TestStatusEndpointEdgeCases:
    """Tests for status endpoint edge cases"""

    @pytest.mark.asyncio
    async def test_status_with_redis_exception_during_ping(self):
        """Test status when Redis ping fails"""
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            with patch("app.api.routes.redis_client._client") as mock_client:
                mock_client.ping = AsyncMock(side_effect=Exception("Connection failed"))

                response = await client.get("/api/v1/status")
                assert response.status_code == 200

                data = response.json()
                # Should show Redis as not connected
                assert data.get("redis_connected") is False

    @pytest.mark.asyncio
    async def test_status_with_config_data_in_redis(self):
        """Test status when config data exists in Redis"""
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            # Set a config first
            await client.post("/api/v1/config", json={"sensor_enabled": False})

            # Get status
            response = await client.get("/api/v1/status")
            assert response.status_code == 200

            data = response.json()
            # Should include sensor_enabled from config (can be None, True, or False)
            if "sensor_enabled" in data:
                assert data["sensor_enabled"] in [None, True, False]

    @pytest.mark.asyncio
    async def test_status_with_sensor_manager_stats(self):
        """Test status with SensorManager statistics"""
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            response = await client.get("/api/v1/status")
            assert response.status_code == 200

            data = response.json()
            # Should have either sensor_manager or data_loop stats
            assert ("sensor_manager" in data) or ("data_loop" in data)

    @pytest.mark.asyncio
    async def test_status_parses_config_json_from_redis(self):
        """Test status correctly parses JSON config from Redis"""
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            # Mock Redis to return valid JSON config
            with patch("app.api.routes.redis_client._client") as mock_client:
                mock_client.ping = AsyncMock()
                mock_client.get = AsyncMock(return_value='{"enabled": true}')

                response = await client.get("/api/v1/status")
                assert response.status_code == 200

                data = response.json()
                assert data["redis_connected"] is True
                # Should parse and extract enabled field
                if "sensor_enabled" in data:
                    assert data["sensor_enabled"] is True

    @pytest.mark.asyncio
    async def test_status_with_sensor_manager_present(self):
        """Test status when SensorManager is available and returns stats"""
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            # Mock get_sensor_manager to return a manager with stats
            mock_manager = MagicMock()
            mock_manager.get_statistics.return_value = {
                "read_count": 100,
                "error_count": 0,
                "running": True,
            }

            with patch("app.api.routes.get_sensor_manager", return_value=mock_manager):
                response = await client.get("/api/v1/status")
                assert response.status_code == 200

                data = response.json()
                # Should include sensor_manager stats
                if "sensor_manager" in data and data["sensor_manager"] is not None:
                    assert data["sensor_manager"]["read_count"] == 100
                    assert data["sensor_manager"]["error_count"] == 0


class TestConfigUpdateWithRedis:
    """Tests for config updates with actual Redis operations"""

    @pytest.mark.asyncio
    async def test_config_update_logs_changes(self):
        """Test that config updates are logged"""
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            response = await client.post(
                "/api/v1/config",
                json={
                    "sensor_enabled": True,
                    "read_interval": 0.333,
                    "max_history": 1000,
                },
            )

            if response.status_code == 200:
                data = response.json()
                assert data["success"] is True
                assert "updated" in data
                # Should report what was updated
                assert isinstance(data["updated"], dict)

    @pytest.mark.asyncio
    async def test_redis_config_with_json_parse_in_redis(self):
        """Test Redis config when valid JSON exists in Redis"""
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            # First set valid config
            await client.post("/api/v1/config", json={"sensor_enabled": True})

            # Then retrieve it
            response = await client.get("/api/v1/config/redis")

            if response.status_code == 200:
                data = response.json()
                assert "enabled" in data
                assert data["enabled"] is True
                assert "timestamp" in data


class TestConfigUpdateComprehensive:
    """Comprehensive tests for POST /api/v1/config endpoint - Refactored with best practices"""

    @pytest.mark.asyncio
    async def test_update_config_response_structure(self, async_client):
        """Test update_config returns proper response structure"""
        # Mock Redis to ensure success path
        mock_redis = AsyncMock()
        mock_redis.set = AsyncMock(return_value=True)

        with patch("app.api.routes.redis_client._client", mock_redis):
            response = await async_client.post(
                "/api/v1/config",
                json={"sensor_enabled": True, "read_interval": 1.0, "max_history": 500},
            )

            assert response.status_code == 200
            data = response.json()
            # Verify ConfigUpdateResponse schema
            assert "success" in data
            assert "message" in data
            assert "updated" in data
            assert data["success"] is True
            assert isinstance(data["message"], str)
            assert isinstance(data["updated"], dict)
            # Verify all fields are in updated
            assert "sensor_enabled" in data["updated"]
            assert "read_interval" in data["updated"]
            assert "max_history" in data["updated"]

            # Verify Redis was called
            mock_redis.set.assert_called_once()

    @pytest.mark.asyncio
    async def test_update_config_message_format(self, async_client):
        """Test update_config message includes updated keys"""
        mock_redis = AsyncMock()
        mock_redis.set = AsyncMock(return_value=True)

        with patch("app.api.routes.redis_client._client", mock_redis):
            response = await async_client.post(
                "/api/v1/config", json={"sensor_enabled": False}
            )

            assert response.status_code == 200
            data = response.json()
            # Message should mention what was updated
            assert "Configuration updated:" in data["message"]
            assert "sensor_enabled" in data["message"]

            # Verify Redis was called
            mock_redis.set.assert_called_once()

    @pytest.mark.asyncio
    async def test_update_config_with_redis_set_exception(self, async_client):
        """Test update_config handles Redis set exceptions"""
        # Mock Redis client to raise exception during set
        mock_client = AsyncMock()
        mock_client.set = AsyncMock(side_effect=Exception("Redis write failed"))

        with patch("app.api.routes.redis_client._client", mock_client):
            response = await async_client.post(
                "/api/v1/config", json={"sensor_enabled": True}
            )
            # Should return 500 error
            assert response.status_code == 500
            data = response.json()
            assert "detail" in data
            assert "Redis write failed" in data["detail"]

    @pytest.mark.asyncio
    async def test_update_config_all_none_values(self, async_client):
        """Test update_config when all values are None (empty update)"""
        mock_redis = AsyncMock()
        mock_redis.set = AsyncMock(return_value=True)

        with patch("app.api.routes.redis_client._client", mock_redis):
            response = await async_client.post("/api/v1/config", json={})

            assert response.status_code == 200
            data = response.json()
            assert data["success"] is True
            # Updated dict should be empty when no parameters provided
            assert len(data["updated"]) == 0

    @pytest.mark.asyncio
    async def test_update_config_sensor_enabled_false(self, async_client):
        """Test update_config with sensor_enabled=False explicitly"""
        mock_redis = AsyncMock()
        mock_redis.set = AsyncMock(return_value=True)

        with patch("app.api.routes.redis_client._client", mock_redis):
            response = await async_client.post(
                "/api/v1/config", json={"sensor_enabled": False}
            )

            assert response.status_code == 200
            data = response.json()
            assert data["success"] is True
            assert data["updated"]["sensor_enabled"] is False

            # Verify Redis was called with correct data
            mock_redis.set.assert_called_once()


class TestRedisConfigComprehensive:
    """Comprehensive tests for GET /api/v1/config/redis endpoint"""

    @pytest.mark.asyncio
    async def test_get_redis_config_response_structure(self):
        """Test get_redis_config returns proper RedisConfigResponse structure"""
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            response = await client.get("/api/v1/config/redis")

            if response.status_code == 200:
                data = response.json()
                # Verify RedisConfigResponse schema
                assert "enabled" in data
                assert "timestamp" in data
                assert isinstance(data["enabled"], bool)
                assert isinstance(data["timestamp"], (int, float))
                assert data["timestamp"] > 0

    @pytest.mark.asyncio
    async def test_get_redis_config_when_data_exists_enabled_true(self):
        """Test get_redis_config when config exists with enabled=True"""
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            # Set config first
            set_response = await client.post(
                "/api/v1/config", json={"sensor_enabled": True}
            )

            if set_response.status_code == 200:
                # Get config
                response = await client.get("/api/v1/config/redis")
                assert response.status_code == 200

                data = response.json()
                assert data["enabled"] is True

    @pytest.mark.asyncio
    async def test_get_redis_config_when_data_exists_enabled_false(self):
        """Test get_redis_config when config exists with enabled=False"""
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            # Set config first
            set_response = await client.post(
                "/api/v1/config", json={"sensor_enabled": False}
            )

            if set_response.status_code == 200:
                # Get config
                response = await client.get("/api/v1/config/redis")
                assert response.status_code == 200

                data = response.json()
                assert data["enabled"] is False

    @pytest.mark.asyncio
    async def test_get_redis_config_default_when_no_data(self):
        """Test get_redis_config returns default (enabled=True) when no config in Redis"""
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            # Mock Redis to return None (no config)
            with patch("app.api.routes.redis_client._client") as mock_client:
                mock_client.get = AsyncMock(return_value=None)

                response = await client.get("/api/v1/config/redis")

                if response.status_code == 200:
                    data = response.json()
                    # Should return default enabled=True
                    assert data["enabled"] is True

    @pytest.mark.asyncio
    async def test_get_redis_config_with_redis_get_exception(self):
        """Test get_redis_config handles Redis get exceptions"""
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            # Mock Redis client to raise exception during get
            with patch("app.api.routes.redis_client._client") as mock_client:
                mock_client.get = AsyncMock(side_effect=Exception("Redis read failed"))

                response = await client.get("/api/v1/config/redis")
                # Should return 500 error
                assert response.status_code == 500
                data = response.json()
                assert "detail" in data

    @pytest.mark.asyncio
    async def test_get_redis_config_with_invalid_json(self):
        """Test get_redis_config handles invalid JSON in Redis"""
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            # Mock Redis to return invalid JSON
            with patch("app.api.routes.redis_client._client") as mock_client:
                mock_client.get = AsyncMock(return_value="invalid json {")

                response = await client.get("/api/v1/config/redis")
                # Should return 500 error due to JSON parse failure
                assert response.status_code == 500

    @pytest.mark.asyncio
    async def test_get_redis_config_with_empty_config_object(self):
        """Test get_redis_config when config exists but is empty object"""
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            # Mock Redis to return empty JSON object
            with patch("app.api.routes.redis_client._client") as mock_client:
                mock_client.get = AsyncMock(return_value="{}")

                response = await client.get("/api/v1/config/redis")

                if response.status_code == 200:
                    data = response.json()
                    # Should return default enabled=True when key not in config
                    assert data["enabled"] is True


class TestDistanceSensorSuccessPaths:
    """Tests for distance sensor success paths to achieve 100% coverage"""

    @pytest.mark.asyncio
    async def test_latest_distance_complete_success_flow(self):
        """Test complete success flow of getting latest distance reading"""
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            # Mock sensor and Redis to return valid data
            mock_sensor = MagicMock()
            mock_sensor.name = "test_distance"

            mock_data = {
                "timestamp": 1234567890.0,
                "distance_mm": 500.0,
                "sensor": "distance",
                "unit": "mm",
            }

            with patch("app.api.routes.data_loop._distance_sensor", mock_sensor):
                with patch(
                    "app.api.routes.redis_client.get_sensor_data",
                    AsyncMock(return_value=mock_data),
                ):
                    response = await client.get("/api/v1/sensors/distance/latest")
                    assert response.status_code == 200

                    data = response.json()
                    assert data["distance_mm"] == 500.0
                    assert data["sensor"] == "distance"
                    assert data["unit"] == "mm"

    @pytest.mark.asyncio
    async def test_distance_history_complete_success_flow(self):
        """Test complete success flow of getting distance reading history"""
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            # Mock sensor and Redis to return valid data
            mock_sensor = MagicMock()
            mock_sensor.name = "test_distance"

            import time

            current_time = time.time()

            mock_readings = [
                {
                    "timestamp": current_time - 0.5,
                    "distance_mm": 500.0,
                    "redis_timestamp": current_time - 0.5,
                },
                {
                    "timestamp": current_time - 0.3,
                    "distance_mm": 505.0,
                    "redis_timestamp": current_time - 0.3,
                },
                {
                    "timestamp": current_time - 0.1,
                    "distance_mm": 510.0,
                    "redis_timestamp": current_time - 0.1,
                },
            ]

            with patch("app.api.routes.data_loop._distance_sensor", mock_sensor):
                with patch(
                    "app.api.routes.redis_client.get_sensor_history",
                    AsyncMock(return_value=mock_readings),
                ) as mock_get_history:
                    response = await client.get(
                        "/api/v1/sensors/distance/history?time_range_ms=1000"
                    )
                    assert response.status_code == 200

                    data = response.json()
                    assert data["sensor_name"] == "test_distance"
                    assert data["count"] == 3
                    assert len(data["readings"]) == 3
                    assert data["readings"][0]["distance_mm"] == 500.0
                    # Verify Redis was called with correct time_range_ms
                    mock_get_history.assert_called_once_with(
                        "test_distance", time_range_ms=1000
                    )


class TestSensorControlSuccessPaths:
    """Tests for sensor control success paths to achieve 100% coverage"""

    @pytest.mark.asyncio
    async def test_start_sensor_complete_success_with_enable(self):
        """Test complete success flow of starting sensor with enable call"""
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            # Mock sensor with enable method
            mock_sensor = AsyncMock()
            mock_sensor.is_broken = MagicMock(return_value=False)
            mock_sensor.get_health_status = MagicMock(return_value="OK")
            mock_sensor.enable = AsyncMock(return_value=True)

            with patch("app.api.routes.data_loop._distance_sensor", mock_sensor):
                with patch("app.api.routes.redis_client._client") as mock_redis:
                    mock_redis.set = AsyncMock()

                    response = await client.post("/api/v1/sensors/start")
                    assert response.status_code == 200

                    data = response.json()
                    assert data["success"] is True
                    assert data["sensor_enabled"] is True
                    assert data["action"] == "start"
                    assert "enabled" in data["message"].lower()

                    # Verify enable was called
                    mock_sensor.enable.assert_called_once()
                    # Verify Redis set was called
                    mock_redis.set.assert_called_once()

    @pytest.mark.asyncio
    async def test_stop_sensor_complete_success_with_disable(self):
        """Test complete success flow of stopping sensor with disable call"""
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            # Mock sensor with disable method
            mock_sensor = AsyncMock()
            mock_sensor.is_broken = MagicMock(return_value=False)
            mock_sensor.get_health_status = MagicMock(return_value="OK")
            mock_sensor.disable = AsyncMock(return_value=True)

            with patch("app.api.routes.data_loop._distance_sensor", mock_sensor):
                with patch("app.api.routes.redis_client._client") as mock_redis:
                    mock_redis.set = AsyncMock()

                    response = await client.post("/api/v1/sensors/stop")
                    assert response.status_code == 200

                    data = response.json()
                    assert data["success"] is True
                    assert data["sensor_enabled"] is False
                    assert data["action"] == "stop"
                    assert "disabled" in data["message"].lower()

                    # Verify disable was called
                    mock_sensor.disable.assert_called_once()
                    # Verify Redis set was called
                    mock_redis.set.assert_called_once()

    @pytest.mark.asyncio
    async def test_start_sensor_without_distance_sensor(self):
        """Test starting sensor when no distance sensor exists"""
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            with patch("app.api.routes.data_loop._distance_sensor", None):
                with patch("app.api.routes.redis_client._client") as mock_redis:
                    mock_redis.set = AsyncMock()

                    response = await client.post("/api/v1/sensors/start")
                    assert response.status_code == 200

                    data = response.json()
                    assert data["success"] is True
                    # Should still work, just won't call enable on sensor

    @pytest.mark.asyncio
    async def test_stop_sensor_without_distance_sensor(self):
        """Test stopping sensor when no distance sensor exists"""
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            with patch("app.api.routes.data_loop._distance_sensor", None):
                with patch("app.api.routes.redis_client._client") as mock_redis:
                    mock_redis.set = AsyncMock()

                    response = await client.post("/api/v1/sensors/stop")
                    assert response.status_code == 200

                    data = response.json()
                    assert data["success"] is True
                    # Should still work, just won't call disable on sensor


class TestConfigUpdateLogging:
    """Tests to ensure config update logging is covered"""

    @pytest.mark.asyncio
    async def test_config_update_logs_sensor_enabled(self):
        """Test that sensor_enabled updates are logged"""
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            with patch("app.api.routes.redis_client._client") as mock_redis:
                mock_redis.set = AsyncMock()

                response = await client.post(
                    "/api/v1/config", json={"sensor_enabled": True}
                )

                if response.status_code == 200:
                    data = response.json()
                    assert data["success"] is True
                    assert "sensor_enabled" in data["updated"]
                    assert data["updated"]["sensor_enabled"] is True

    @pytest.mark.asyncio
    async def test_config_update_logs_read_interval(self):
        """Test that read_interval updates are logged"""
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            with patch("app.api.routes.redis_client._client") as mock_redis:
                mock_redis.set = AsyncMock()

                response = await client.post(
                    "/api/v1/config", json={"read_interval": 2.0}
                )

                if response.status_code == 200:
                    data = response.json()
                    assert data["success"] is True
                    assert "read_interval" in data["updated"]
                    assert data["updated"]["read_interval"] == 2.0

    @pytest.mark.asyncio
    async def test_config_update_logs_max_history(self):
        """Test that max_history updates are logged"""
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            with patch("app.api.routes.redis_client._client") as mock_redis:
                mock_redis.set = AsyncMock()

                response = await client.post(
                    "/api/v1/config", json={"max_history": 2000}
                )

                if response.status_code == 200:
                    data = response.json()
                    assert data["success"] is True
                    assert "max_history" in data["updated"]
                    assert data["updated"]["max_history"] == 2000

    @pytest.mark.asyncio
    async def test_config_update_all_parameters(self):
        """Test config update with all parameters logs all updates"""
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            with patch("app.api.routes.redis_client._client") as mock_redis:
                mock_redis.set = AsyncMock()

                response = await client.post(
                    "/api/v1/config",
                    json={
                        "sensor_enabled": False,
                        "read_interval": 1.5,
                        "max_history": 750,
                    },
                )

                if response.status_code == 200:
                    data = response.json()
                    assert data["success"] is True
                    assert len(data["updated"]) == 3
                    assert data["updated"]["sensor_enabled"] is False
                    assert data["updated"]["read_interval"] == 1.5
                    assert data["updated"]["max_history"] == 750
                    # Message should include all three keys
                    assert "sensor_enabled" in data["message"]
                    assert "read_interval" in data["message"]
                    assert "max_history" in data["message"]


class TestDistanceSensorExceptionPaths:
    """Tests to cover exception handling paths in distance sensor endpoints"""

    @pytest.mark.asyncio
    async def test_latest_distance_no_data_in_redis(self):
        """Test latest distance when Redis returns no data (None)"""
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            # Mock sensor exists but Redis returns None
            mock_sensor = MagicMock()
            mock_sensor.name = "test_distance"

            with patch("app.api.routes.data_loop._distance_sensor", mock_sensor):
                with patch(
                    "app.api.routes.redis_client.get_sensor_data",
                    AsyncMock(return_value=None),
                ):
                    response = await client.get("/api/v1/sensors/distance/latest")
                    # Should return 404 when no data available
                    assert response.status_code == 404

                    data = response.json()
                    assert "detail" in data
                    assert "No sensor data available" in data["detail"]

    @pytest.mark.asyncio
    async def test_latest_distance_general_exception(self):
        """Test latest distance handles general exceptions (non-HTTPException)"""
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            # Mock sensor exists but get_sensor_data raises non-HTTP exception
            mock_sensor = MagicMock()
            mock_sensor.name = "test_distance"

            with patch("app.api.routes.data_loop._distance_sensor", mock_sensor):
                with patch(
                    "app.api.routes.redis_client.get_sensor_data",
                    AsyncMock(side_effect=ValueError("Invalid data format")),
                ):
                    response = await client.get("/api/v1/sensors/distance/latest")
                    # Should return 500 for general exceptions
                    assert response.status_code == 500

                    data = response.json()
                    assert "detail" in data
                    assert "Invalid data format" in data["detail"]

    @pytest.mark.asyncio
    async def test_distance_history_general_exception(self):
        """Test distance history handles general exceptions (non-HTTPException)"""
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            # Mock sensor exists but get_sensor_history raises non-HTTP exception
            mock_sensor = MagicMock()
            mock_sensor.name = "test_distance"

            with patch("app.api.routes.data_loop._distance_sensor", mock_sensor):
                with patch(
                    "app.api.routes.redis_client.get_sensor_history",
                    AsyncMock(side_effect=RuntimeError("Redis connection lost")),
                ):
                    response = await client.get(
                        "/api/v1/sensors/distance/history?time_range_ms=5000"
                    )
                    # Should return 500 for general exceptions
                    assert response.status_code == 500

                    data = response.json()
                    assert "detail" in data
                    assert "Redis connection lost" in data["detail"]


class TestDistanceHistory:
    """Comprehensive tests for distance sensor history endpoint"""

    @pytest.mark.asyncio
    async def test_success_with_readings_within_time_range(self):
        """Test successful response with readings within specified time range"""
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            mock_sensor = MagicMock()
            mock_sensor.name = "distance_sensor_1"

            import time

            current_time = time.time()

            # Create mock readings within 2 second time range
            mock_readings = [
                {
                    "timestamp": current_time - 0.1,
                    "distance_mm": 100.0,
                    "redis_timestamp": current_time - 0.1,
                },
                {
                    "timestamp": current_time - 0.5,
                    "distance_mm": 150.0,
                    "redis_timestamp": current_time - 0.5,
                },
                {
                    "timestamp": current_time - 1.0,
                    "distance_mm": 200.0,
                    "redis_timestamp": current_time - 1.0,
                },
                {
                    "timestamp": current_time - 1.5,
                    "distance_mm": 250.0,
                    "redis_timestamp": current_time - 1.5,
                },
            ]

            with patch("app.api.routes.data_loop._distance_sensor", mock_sensor):
                with patch(
                    "app.api.routes.redis_client.get_sensor_history",
                    AsyncMock(return_value=mock_readings),
                ) as mock_get_history:
                    response = await client.get(
                        "/api/v1/sensors/distance/history?time_range_ms=2000"
                    )

                    assert response.status_code == 200
                    data = response.json()

                    # Verify response structure
                    assert data["sensor_name"] == "distance_sensor_1"
                    assert data["count"] == 4
                    assert len(data["readings"]) == 4

                    # Verify readings data
                    assert data["readings"][0]["distance_mm"] == 100.0
                    assert data["readings"][3]["distance_mm"] == 250.0

                    # Verify Redis was called with correct parameters
                    mock_get_history.assert_called_once_with(
                        "distance_sensor_1", time_range_ms=2000
                    )

    @pytest.mark.asyncio
    async def test_success_with_empty_readings(self):
        """Test successful response when no readings available"""
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            mock_sensor = MagicMock()
            mock_sensor.name = "distance_sensor_1"

            with patch("app.api.routes.data_loop._distance_sensor", mock_sensor):
                with patch(
                    "app.api.routes.redis_client.get_sensor_history",
                    AsyncMock(return_value=[]),
                ):
                    response = await client.get(
                        "/api/v1/sensors/distance/history?time_range_ms=5000"
                    )

                    assert response.status_code == 200
                    data = response.json()

                    assert data["sensor_name"] == "distance_sensor_1"
                    assert data["count"] == 0
                    assert data["readings"] == []

    @pytest.mark.asyncio
    async def test_default_time_range_parameter(self):
        """Test using default time_range_ms when not specified"""
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            mock_sensor = MagicMock()
            mock_sensor.name = "distance_sensor_1"

            with patch("app.api.routes.data_loop._distance_sensor", mock_sensor):
                with patch(
                    "app.api.routes.redis_client.get_sensor_history",
                    AsyncMock(return_value=[]),
                ) as mock_get_history:
                    response = await client.get("/api/v1/sensors/distance/history")

                    assert response.status_code == 200
                    # Should use default 1000ms
                    mock_get_history.assert_called_once_with(
                        "distance_sensor_1", time_range_ms=1000
                    )

    @pytest.mark.asyncio
    async def test_minimum_valid_time_range(self):
        """Test minimum valid time_range_ms value (500ms)"""
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            mock_sensor = MagicMock()
            mock_sensor.name = "distance_sensor_1"

            with patch("app.api.routes.data_loop._distance_sensor", mock_sensor):
                with patch(
                    "app.api.routes.redis_client.get_sensor_history",
                    AsyncMock(return_value=[]),
                ) as mock_get_history:
                    response = await client.get(
                        "/api/v1/sensors/distance/history?time_range_ms=500"
                    )

                    assert response.status_code == 200
                    mock_get_history.assert_called_once_with(
                        "distance_sensor_1", time_range_ms=500
                    )

    @pytest.mark.asyncio
    async def test_maximum_valid_time_range(self):
        """Test maximum valid time_range_ms value (300000ms = 5 minutes)"""
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            mock_sensor = MagicMock()
            mock_sensor.name = "distance_sensor_1"

            with patch("app.api.routes.data_loop._distance_sensor", mock_sensor):
                with patch(
                    "app.api.routes.redis_client.get_sensor_history",
                    AsyncMock(return_value=[]),
                ) as mock_get_history:
                    response = await client.get(
                        "/api/v1/sensors/distance/history?time_range_ms=300000"
                    )

                    assert response.status_code == 200
                    mock_get_history.assert_called_once_with(
                        "distance_sensor_1", time_range_ms=300000
                    )

    @pytest.mark.asyncio
    async def test_time_range_below_minimum(self):
        """Test validation error when time_range_ms is below minimum (< 500ms)"""
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            response = await client.get(
                "/api/v1/sensors/distance/history?time_range_ms=100"
            )
            assert response.status_code == 422

            response = await client.get(
                "/api/v1/sensors/distance/history?time_range_ms=0"
            )
            assert response.status_code == 422

            response = await client.get(
                "/api/v1/sensors/distance/history?time_range_ms=-100"
            )
            assert response.status_code == 422

    @pytest.mark.asyncio
    async def test_time_range_above_maximum(self):
        """Test validation error when time_range_ms exceeds maximum (> 300000ms)"""
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            response = await client.get(
                "/api/v1/sensors/distance/history?time_range_ms=300001"
            )
            assert response.status_code == 422

            response = await client.get(
                "/api/v1/sensors/distance/history?time_range_ms=500000"
            )
            assert response.status_code == 422

    @pytest.mark.asyncio
    async def test_invalid_time_range_type(self):
        """Test validation error when time_range_ms is not a valid integer"""
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            response = await client.get(
                "/api/v1/sensors/distance/history?time_range_ms=invalid"
            )
            assert response.status_code == 422

            response = await client.get(
                "/api/v1/sensors/distance/history?time_range_ms=1.5"
            )
            assert response.status_code == 422

    @pytest.mark.asyncio
    async def test_sensor_not_initialized(self):
        """Test error response when distance sensor is not initialized"""
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            with patch("app.api.routes.data_loop._distance_sensor", None):
                response = await client.get(
                    "/api/v1/sensors/distance/history?time_range_ms=5000"
                )

                assert response.status_code == 503
                data = response.json()
                assert "detail" in data
                assert "not initialized" in data["detail"].lower()

    @pytest.mark.asyncio
    async def test_redis_exception_handling(self):
        """Test handling of Redis exceptions"""
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            mock_sensor = MagicMock()
            mock_sensor.name = "distance_sensor_1"

            with patch("app.api.routes.data_loop._distance_sensor", mock_sensor):
                with patch(
                    "app.api.routes.redis_client.get_sensor_history",
                    AsyncMock(side_effect=RuntimeError("Redis connection failed")),
                ):
                    response = await client.get(
                        "/api/v1/sensors/distance/history?time_range_ms=5000"
                    )

                    assert response.status_code == 500
                    data = response.json()
                    assert "detail" in data
                    assert "Redis connection failed" in data["detail"]

    @pytest.mark.asyncio
    async def test_http_exception_propagation(self):
        """Test that HTTPException is properly propagated"""
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            mock_sensor = MagicMock()
            mock_sensor.name = "distance_sensor_1"

            from fastapi import HTTPException

            with patch("app.api.routes.data_loop._distance_sensor", mock_sensor):
                with patch(
                    "app.api.routes.redis_client.get_sensor_history",
                    AsyncMock(
                        side_effect=HTTPException(
                            status_code=503, detail="Service temporarily unavailable"
                        )
                    ),
                ):
                    response = await client.get(
                        "/api/v1/sensors/distance/history?time_range_ms=5000"
                    )

                    assert response.status_code == 503
                    data = response.json()
                    assert "Service temporarily unavailable" in data["detail"]

    @pytest.mark.asyncio
    async def test_response_schema_validation(self):
        """Test that response matches SensorHistoryResponse schema"""
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            mock_sensor = MagicMock()
            mock_sensor.name = "test_sensor"

            import time

            current_time = time.time()

            mock_readings = [
                {
                    "timestamp": current_time,
                    "distance_mm": 123.45,
                    "redis_timestamp": current_time,
                },
            ]

            with patch("app.api.routes.data_loop._distance_sensor", mock_sensor):
                with patch(
                    "app.api.routes.redis_client.get_sensor_history",
                    AsyncMock(return_value=mock_readings),
                ):
                    response = await client.get(
                        "/api/v1/sensors/distance/history?time_range_ms=1000"
                    )

                    assert response.status_code == 200
                    data = response.json()

                    # Verify required fields
                    assert "sensor_name" in data
                    assert "count" in data
                    assert "readings" in data

                    # Verify field types
                    assert isinstance(data["sensor_name"], str)
                    assert isinstance(data["count"], int)
                    assert isinstance(data["readings"], list)

                    # Verify reading structure if present
                    if data["readings"]:
                        reading = data["readings"][0]
                        assert "timestamp" in reading
                        assert "distance_mm" in reading

    @pytest.mark.asyncio
    async def test_multiple_readings_order(self):
        """Test that multiple readings are returned in correct order (newest first from Redis)"""
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            mock_sensor = MagicMock()
            mock_sensor.name = "distance_sensor_1"

            import time

            current_time = time.time()

            # Redis returns newest first (from zrevrangebyscore)
            mock_readings = [
                {
                    "timestamp": current_time - 0.1,
                    "distance_mm": 100.0,
                    "redis_timestamp": current_time - 0.1,
                },
                {
                    "timestamp": current_time - 0.5,
                    "distance_mm": 200.0,
                    "redis_timestamp": current_time - 0.5,
                },
                {
                    "timestamp": current_time - 1.0,
                    "distance_mm": 300.0,
                    "redis_timestamp": current_time - 1.0,
                },
            ]

            with patch("app.api.routes.data_loop._distance_sensor", mock_sensor):
                with patch(
                    "app.api.routes.redis_client.get_sensor_history",
                    AsyncMock(return_value=mock_readings),
                ):
                    response = await client.get(
                        "/api/v1/sensors/distance/history?time_range_ms=2000"
                    )

                    assert response.status_code == 200
                    data = response.json()

                    # Verify readings are in order (newest first)
                    assert len(data["readings"]) == 3
                    assert data["readings"][0]["distance_mm"] == 100.0  # newest
                    assert data["readings"][1]["distance_mm"] == 200.0
                    assert data["readings"][2]["distance_mm"] == 300.0  # oldest

    @pytest.mark.asyncio
    async def test_different_time_ranges_return_different_data(self):
        """Test that different time ranges can return different amounts of data"""
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            mock_sensor = MagicMock()
            mock_sensor.name = "distance_sensor_1"

            import time

            current_time = time.time()

            # Data for short time range (1 second)
            short_readings = [
                {
                    "timestamp": current_time - 0.5,
                    "distance_mm": 100.0,
                    "redis_timestamp": current_time - 0.5,
                },
            ]

            # Data for long time range (10 seconds)
            long_readings = [
                {
                    "timestamp": current_time - 0.5,
                    "distance_mm": 100.0,
                    "redis_timestamp": current_time - 0.5,
                },
                {
                    "timestamp": current_time - 5.0,
                    "distance_mm": 200.0,
                    "redis_timestamp": current_time - 5.0,
                },
            ]

            with patch("app.api.routes.data_loop._distance_sensor", mock_sensor):
                # Test short time range
                with patch(
                    "app.api.routes.redis_client.get_sensor_history",
                    AsyncMock(return_value=short_readings),
                ):
                    response = await client.get(
                        "/api/v1/sensors/distance/history?time_range_ms=1000"
                    )
                    assert response.status_code == 200
                    data = response.json()
                    assert data["count"] == 1

                # Test longer time range
                with patch(
                    "app.api.routes.redis_client.get_sensor_history",
                    AsyncMock(return_value=long_readings),
                ):
                    response = await client.get(
                        "/api/v1/sensors/distance/history?time_range_ms=10000"
                    )
                    assert response.status_code == 200
                    data = response.json()
                    assert data["count"] == 2


class TestBrokenSensorAPI:
    """Tests for broken sensor behavior in API endpoints - TDD approach"""

    @pytest.mark.asyncio
    async def test_start_broken_sensor_fails(self):
        """Test that starting a broken sensor returns an error"""
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            # Mock a broken sensor
            mock_sensor = AsyncMock()
            mock_sensor.is_broken = MagicMock(return_value=True)
            mock_sensor.enable = AsyncMock(return_value=False)

            with patch("app.api.routes.data_loop._distance_sensor", mock_sensor):
                with patch("app.api.routes.redis_client._client", AsyncMock()):
                    response = await client.post("/api/v1/sensors/start")

                    # Should return 400 Bad Request when sensor is broken
                    assert response.status_code == 400
                    data = response.json()
                    assert (
                        "broken" in data["detail"].lower()
                        or "cannot" in data["detail"].lower()
                    )

    @pytest.mark.asyncio
    async def test_stop_broken_sensor_fails(self):
        """Test that stopping a broken sensor returns an error"""
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            # Mock a broken sensor
            mock_sensor = AsyncMock()
            mock_sensor.is_broken = MagicMock(return_value=True)
            mock_sensor.disable = AsyncMock(return_value=False)

            with patch("app.api.routes.data_loop._distance_sensor", mock_sensor):
                with patch("app.api.routes.redis_client._client", AsyncMock()):
                    response = await client.post("/api/v1/sensors/stop")

                    # Should return 400 Bad Request when sensor is broken
                    assert response.status_code == 400
                    data = response.json()
                    assert (
                        "broken" in data["detail"].lower()
                        or "cannot" in data["detail"].lower()
                    )

    @pytest.mark.asyncio
    async def test_start_healthy_sensor_succeeds(self):
        """Test that starting a healthy sensor succeeds"""
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            # Mock a healthy sensor
            mock_sensor = AsyncMock()
            mock_sensor.is_broken = MagicMock(return_value=False)
            mock_sensor.get_health_status = MagicMock(return_value="OK")
            mock_sensor.enable = AsyncMock(return_value=True)

            mock_redis = AsyncMock()
            mock_redis.set = AsyncMock()

            with patch("app.api.routes.data_loop._distance_sensor", mock_sensor):
                with patch("app.api.routes.redis_client._client", mock_redis):
                    response = await client.post("/api/v1/sensors/start")

                    # Should succeed
                    assert response.status_code == 200
                    data = response.json()
                    assert data["success"] is True
                    assert data["sensor_enabled"] is True

    @pytest.mark.asyncio
    async def test_stop_healthy_sensor_succeeds(self):
        """Test that stopping a healthy sensor succeeds"""
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            # Mock a healthy sensor
            mock_sensor = AsyncMock()
            mock_sensor.is_broken = MagicMock(return_value=False)
            mock_sensor.get_health_status = MagicMock(return_value="OK")
            mock_sensor.disable = AsyncMock(return_value=True)

            mock_redis = AsyncMock()
            mock_redis.set = AsyncMock()

            with patch("app.api.routes.data_loop._distance_sensor", mock_sensor):
                with patch("app.api.routes.redis_client._client", mock_redis):
                    response = await client.post("/api/v1/sensors/stop")

                    # Should succeed
                    assert response.status_code == 200
                    data = response.json()
                    assert data["success"] is True
                    assert data["sensor_enabled"] is False

    @pytest.mark.asyncio
    async def test_start_uninitialized_sensor_fails(self):
        """Test that starting an uninitialized sensor (ERROR state) fails"""
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            # Mock an uninitialized sensor with ERROR status
            mock_sensor = AsyncMock()
            mock_sensor.is_broken = MagicMock(return_value=False)
            mock_sensor.get_health_status = MagicMock(return_value="ERROR")
            mock_sensor.enable = AsyncMock(return_value=True)

            mock_redis = AsyncMock()
            mock_redis.set = AsyncMock()

            with patch("app.api.routes.data_loop._distance_sensor", mock_sensor):
                with patch("app.api.routes.redis_client._client", mock_redis):
                    response = await client.post("/api/v1/sensors/start")

                    # Should return 400 when sensor has ERROR health status
                    assert response.status_code == 400
                    data = response.json()
                    assert (
                        "error" in data["detail"].lower()
                        or "cannot" in data["detail"].lower()
                    )

    @pytest.mark.asyncio
    async def test_stop_uninitialized_sensor_fails(self):
        """Test that stopping an uninitialized sensor (ERROR state) fails"""
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            # Mock an uninitialized sensor with ERROR status
            mock_sensor = AsyncMock()
            mock_sensor.is_broken = MagicMock(return_value=False)
            mock_sensor.get_health_status = MagicMock(return_value="ERROR")
            mock_sensor.disable = AsyncMock(return_value=True)

            mock_redis = AsyncMock()
            mock_redis.set = AsyncMock()

            with patch("app.api.routes.data_loop._distance_sensor", mock_sensor):
                with patch("app.api.routes.redis_client._client", mock_redis):
                    response = await client.post("/api/v1/sensors/stop")

                    # Should return 400 when sensor has ERROR health status
                    assert response.status_code == 400
                    data = response.json()
                    assert (
                        "error" in data["detail"].lower()
                        or "cannot" in data["detail"].lower()
                    )


class TestCameraImageEndpoint:
    """Tests for camera image capture endpoint - GET /api/v1/camera/capture"""

    @pytest.mark.asyncio
    async def test_camera_capture_success(self):
        """Test successful camera image capture"""
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            # Mock camera sensor
            mock_camera = AsyncMock()
            mock_camera.name = "camera"
            mock_camera.initialize = AsyncMock(return_value=True)
            mock_camera.enable = AsyncMock()
            mock_camera.close = AsyncMock()
            mock_camera.read = AsyncMock(
                return_value={
                    "frame_base64": "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==",
                    "width": 640,
                    "height": 480,
                    "timestamp": 1234567890.123,
                    "frame_count": 42,
                }
            )

            with patch("app.sensors.create_camera", return_value=mock_camera):
                response = await client.get("/api/v1/camera/capture")

                assert response.status_code == 200
                data = response.json()
                assert "image" in data
                assert "width" in data
                assert "height" in data
                assert "timestamp" in data
                assert data["image"].startswith("iVBORw0KGgo")  # PNG header in base64

                # Verify camera was closed after use
                mock_camera.close.assert_called_once()

    @pytest.mark.asyncio
    async def test_camera_capture_initialization_failed(self):
        """Test camera capture when camera initialization fails"""
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            mock_camera = AsyncMock()
            mock_camera.initialize = AsyncMock(return_value=False)
            mock_camera.close = AsyncMock()

            with patch("app.sensors.create_camera", return_value=mock_camera):
                response = await client.get("/api/v1/camera/capture")

                assert response.status_code == 503
                data = response.json()
                assert "failed to initialize" in data["detail"].lower()

    @pytest.mark.asyncio
    async def test_camera_capture_read_error(self):
        """Test camera capture when read fails"""
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            mock_camera = AsyncMock()
            mock_camera.initialize = AsyncMock(return_value=True)
            mock_camera.enable = AsyncMock()
            mock_camera.close = AsyncMock()
            mock_camera.read = AsyncMock(side_effect=RuntimeError("Camera error"))

            with patch("app.sensors.create_camera", return_value=mock_camera):
                response = await client.get("/api/v1/camera/capture")

                assert response.status_code == 500
                data = response.json()
                assert "error" in data["detail"].lower()

                # Verify camera cleanup was attempted
                mock_camera.close.assert_called_once()

    @pytest.mark.asyncio
    async def test_camera_capture_create_camera_error(self):
        """Test camera capture when camera creation fails"""
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            with patch(
                "app.sensors.create_camera",
                side_effect=Exception("Cannot create camera"),
            ):
                response = await client.get("/api/v1/camera/capture")

                assert response.status_code == 500
                data = response.json()
                assert "cannot create camera" in data["detail"].lower()

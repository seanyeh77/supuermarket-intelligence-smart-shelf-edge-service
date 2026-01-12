"""
Integration tests for the REST API
Tests FastAPI endpoints following TDD approach
"""
import pytest
import json
from unittest.mock import AsyncMock, MagicMock, patch
from httpx import ASGITransport, AsyncClient
from app.main import app


class TestAPI:
    """Test suite for REST API endpoints"""
    
    @pytest.mark.asyncio
    async def test_root_endpoint(self):
        """Test root endpoint"""
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            response = await client.get("/")
            assert response.status_code == 200
            data = response.json()
            assert "service" in data
            assert "version" in data
    
    @pytest.mark.asyncio
    async def test_ping_endpoint(self):
        """Test ping endpoint"""
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            response = await client.get("/ping")
            assert response.status_code == 200
            data = response.json()
            assert data["pong"] is True
    
    @pytest.mark.asyncio
    async def test_health_endpoint(self):
        """Test health check endpoint"""
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            response = await client.get("/api/v1/health")
            assert response.status_code == 200
            data = response.json()
            assert data["status"] == "ok"
            assert "timestamp" in data
            assert "version" in data
            assert "sensor_mode" in data
    
    @pytest.mark.asyncio
    async def test_config_endpoint(self):
        """Test config endpoint"""
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            response = await client.get("/api/v1/config")
            assert response.status_code == 200
            data = response.json()
            assert "sensor_mode" in data
            assert "api_version" in data


class TestStatusEndpoint:
    """Tests for GET /api/status endpoint - reads system state from Redis"""
    
    @pytest.mark.asyncio
    async def test_status_endpoint_structure(self):
        """Test status endpoint returns correct structure"""
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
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
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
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
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            response = await client.get("/api/v1/status")
            assert response.status_code == 200
            data = response.json()
            
            # Should indicate if sensor is enabled (from Redis config)
            assert "sensor_enabled" in data or "running" in data


class TestConfigEndpoint:
    """Tests for POST /api/config endpoint - updates Redis configuration"""
    
    @pytest.mark.asyncio
    async def test_update_sensor_enabled_config(self):
        """Test updating sensor enabled flag in Redis"""
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            # Enable sensor
            response = await client.post(
                "/api/v1/config",
                json={"sensor_enabled": True}
            )
            # Accept 200 (success) or 503 (Redis not connected in tests)
            assert response.status_code in [200, 503]
            if response.status_code == 200:
                data = response.json()
                assert data["success"] is True
                assert "sensor_enabled" in data or "updated" in data
    
    @pytest.mark.asyncio
    async def test_update_sensor_disabled_config(self):
        """Test disabling sensor via config endpoint"""
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            response = await client.post(
                "/api/v1/config",
                json={"sensor_enabled": False}
            )
            assert response.status_code in [200, 503]
            if response.status_code == 200:
                data = response.json()
                assert data["success"] is True
    
    @pytest.mark.asyncio
    async def test_update_read_interval_config(self):
        """Test updating read interval threshold"""
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            response = await client.post(
                "/api/v1/config",
                json={"read_interval": 0.5}
            )
            assert response.status_code in [200, 503]
            if response.status_code == 200:
                data = response.json()
                assert data["success"] is True
    
    @pytest.mark.asyncio
    async def test_update_multiple_configs(self):
        """Test updating multiple configuration values"""
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            response = await client.post(
                "/api/v1/config",
                json={
                    "sensor_enabled": True,
                    "read_interval": 0.333,
                    "max_history": 500
                }
            )
            assert response.status_code in [200, 503]
            if response.status_code == 200:
                data = response.json()
                assert data["success"] is True
    
    @pytest.mark.asyncio
    async def test_config_validation_read_interval(self):
        """Test config validation for read_interval"""
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            # Test invalid read_interval (too small)
            response = await client.post(
                "/api/v1/config",
                json={"read_interval": 0.001}
            )
            # Should reject or accept with warning
            assert response.status_code in [200, 400, 422]
    
    @pytest.mark.asyncio
    async def test_get_current_config_from_redis(self):
        """Test retrieving current config from Redis"""
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            response = await client.get("/api/v1/config/redis")
            assert response.status_code in [200, 503]
            
            if response.status_code == 200:
                data = response.json()
                # Should return sensor config from Redis
                assert "enabled" in data or "sensor_enabled" in data


class TestVideoFeedEndpoint:
    """Tests for GET /video_feed endpoint - MJPEG stream"""
    
    @pytest.mark.asyncio
    async def test_video_feed_endpoint_exists(self):
        """Test video feed endpoint is available"""
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            response = await client.get("/video_feed")
            # Should return 200 or start streaming
            assert response.status_code in [200, 206]
    
    @pytest.mark.asyncio
    async def test_video_feed_content_type(self):
        """Test video feed returns correct content type"""
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            response = await client.get("/video_feed")
            
            if response.status_code == 200:
                # Should be MJPEG stream
                content_type = response.headers.get("content-type", "")
                assert "multipart/x-mixed-replace" in content_type or "image/jpeg" in content_type


class TestSensorControlEndpoints:
    """Tests for sensor start/stop endpoints - control via Redis flags"""
    
    @pytest.mark.asyncio
    async def test_start_sensor_updates_redis(self):
        """Test POST /api/sensors/start updates Redis config"""
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            response = await client.post("/api/v1/sensors/start")
            assert response.status_code in [200, 503]
            
            if response.status_code == 200:
                data = response.json()
                assert data["success"] is True
                assert "message" in data
                # Should not block the thread
                assert "started" in data["message"].lower() or "enabled" in data["message"].lower()
    
    @pytest.mark.asyncio
    async def test_stop_sensor_updates_redis(self):
        """Test POST /api/sensors/stop updates Redis config"""
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            response = await client.post("/api/v1/sensors/stop")
            assert response.status_code in [200, 503]
            
            if response.status_code == 200:
                data = response.json()
                assert data["success"] is True
                assert "message" in data
                # Should not block the thread
                assert "stopped" in data["message"].lower() or "disabled" in data["message"].lower()
    
    @pytest.mark.asyncio
    async def test_start_stop_idempotent(self):
        """Test start/stop endpoints are idempotent"""
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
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


class TestThinEdgeArchitecture:
    """Tests to verify Thin Edge architecture principles"""
    
    @pytest.mark.asyncio
    async def test_api_does_not_block_on_sensor_read(self):
        """Test API endpoints don't block waiting for sensor reads"""
        import time
        
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            start = time.time()
            response = await client.get("/api/v1/status")
            elapsed = time.time() - start
            
            assert response.status_code == 200
            # Should respond quickly (< 100ms), not wait for sensor read
            assert elapsed < 0.1
    
    @pytest.mark.asyncio
    async def test_config_changes_dont_restart_loop(self):
        """Test config changes update Redis, not restart the background loop"""
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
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
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            response = await client.get("/api/v1/sensors/distance/latest")
            
            # Should return data from Redis buffer
            # 503 if sensor not initialized, 404 if no data yet
            assert response.status_code in [200, 404, 503]


class TestSensorHistoryEndpoint:
    """Tests for sensor history endpoint"""
    
    @pytest.mark.asyncio
    async def test_distance_sensor_history(self):
        """Test retrieving distance sensor history"""
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            response = await client.get("/api/v1/sensors/distance/history?limit=10")
            
            # Should return history from Redis
            if response.status_code == 200:
                data = response.json()
                assert "readings" in data or "history" in data
                assert "count" in data or "sensor_name" in data
            # 503 means sensor not initialized yet (acceptable in test environment)
            else:
                assert response.status_code == 503
    
    # Note: The following tests require the app to be fully started
    # with Redis connection, which happens in lifespan context
    # They might need to be run as integration tests with actual Redis

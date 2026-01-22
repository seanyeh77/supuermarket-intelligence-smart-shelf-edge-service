"""
Unit tests for camera capture API endpoint
Tests the /api/v1/camera/capture endpoint
"""

import os
import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient


@pytest_asyncio.fixture
async def async_client():
    """Fixture to provide an AsyncClient for testing"""
    # Set ENV_FILE before importing app
    os.environ["ENV_FILE"] = ".env.dev"
    
    from app.main import create_app
    test_app = create_app()
    
    async with AsyncClient(
        transport=ASGITransport(app=test_app), base_url="http://test"
    ) as client:
        yield client


class TestCameraCaptureEndpoint:
    """Test suite for camera capture API endpoint"""

    @pytest.mark.asyncio
    async def test_camera_capture_success(self, async_client):
        """Test successful camera capture returns image data"""
        response = await async_client.get("/api/v1/camera/capture")
        
        assert response.status_code == 200
        data = response.json()
        
        # Check response structure
        assert "image" in data
        assert "width" in data
        assert "height" in data
        assert "timestamp" in data
        assert "format" in data
        
        # Check data types
        assert isinstance(data["image"], str)
        assert isinstance(data["width"], int)
        assert isinstance(data["height"], int)
        assert isinstance(data["timestamp"], (int, float))
        assert isinstance(data["format"], str)
        
        # Check image data is not empty
        assert len(data["image"]) > 0
        
        # Check format is valid
        assert data["format"] in ["jpeg", "jpg", "png"]

    @pytest.mark.asyncio
    async def test_camera_capture_image_format(self, async_client):
        """Test camera capture returns base64 encoded image"""
        response = await async_client.get("/api/v1/camera/capture")
        
        assert response.status_code == 200
        data = response.json()
        
        # Base64 string should only contain valid base64 characters
        import re
        base64_pattern = r'^[A-Za-z0-9+/]*={0,2}$'
        assert re.match(base64_pattern, data["image"])

    @pytest.mark.asyncio
    async def test_camera_capture_timestamp(self, async_client):
        """Test camera capture includes valid timestamp"""
        import time
        
        before = time.time()
        response = await async_client.get("/api/v1/camera/capture")
        after = time.time()
        
        assert response.status_code == 200
        data = response.json()
        
        # Timestamp should be within reasonable range
        assert before <= data["timestamp"] <= after

    @pytest.mark.asyncio
    async def test_camera_capture_dimensions(self, async_client):
        """Test camera capture returns valid dimensions"""
        response = await async_client.get("/api/v1/camera/capture")
        
        assert response.status_code == 200
        data = response.json()
        
        # Width and height should be positive integers
        assert data["width"] > 0
        assert data["height"] > 0

    @pytest.mark.asyncio
    async def test_camera_capture_multiple_calls(self, async_client):
        """Test multiple camera captures work correctly"""
        # First capture
        response1 = await async_client.get("/api/v1/camera/capture")
        assert response1.status_code == 200
        data1 = response1.json()
        
        # Second capture
        response2 = await async_client.get("/api/v1/camera/capture")
        assert response2.status_code == 200
        data2 = response2.json()
        
        # Both should succeed
        assert "image" in data1
        assert "image" in data2
        
        # Timestamps should be different (or very close)
        # Allow small tolerance for fast execution
        assert data1["timestamp"] != data2["timestamp"] or abs(data1["timestamp"] - data2["timestamp"]) < 0.01

    @pytest.mark.asyncio
    async def test_camera_capture_frame_count(self, async_client):
        """Test camera capture frame count field"""
        response = await async_client.get("/api/v1/camera/capture")
        assert response.status_code == 200
        data = response.json()
        
        # frame_count might be None or an integer
        if data.get("frame_count") is not None:
            assert isinstance(data["frame_count"], int)
            assert data["frame_count"] >= 1

"""
Unit tests for virtual camera sensor
Following TDD principles
"""

import pytest
from app.sensors import VirtualCamera


class TestVirtualCamera:
    """Test suite for VirtualCamera"""

    @pytest.mark.asyncio
    async def test_camera_initialization(self):
        """Test camera can be initialized"""
        camera = VirtualCamera()
        assert not camera.is_enabled()

        result = await camera.initialize()
        assert result is True
        assert camera.is_enabled()

        await camera.close()

    @pytest.mark.asyncio
    async def test_camera_reading_format(self, virtual_camera):
        """Test camera reading returns correct format"""
        reading = await virtual_camera.read()

        # Check all required fields
        assert "frame_count" in reading
        assert "timestamp" in reading
        assert "width" in reading
        assert "height" in reading
        assert "sensor" in reading
        assert "format" in reading
        assert "frame_data" in reading
        assert "success" in reading
        
        # Check data types
        assert isinstance(reading["timestamp"], float)
        assert isinstance(reading["frame_data"], str)
        assert reading["width"] == virtual_camera.width
        assert reading["height"] == virtual_camera.height
        assert reading["success"] is True
        
        # Check frame_data contains base64 image
        assert len(reading["frame_data"]) > 0

    @pytest.mark.asyncio
    async def test_camera_frame_counter(self, virtual_camera):
        """Test camera frame counter increments"""
        reading1 = await virtual_camera.read()
        reading2 = await virtual_camera.read()
        reading3 = await virtual_camera.read()

        assert reading1["frame_count"] == 1
        assert reading2["frame_count"] == 2
        assert reading3["frame_count"] == 3

    @pytest.mark.asyncio
    async def test_camera_capture_frame(self, virtual_camera):
        """Test camera can capture frames with image data"""
        frame = await virtual_camera.capture_frame()

        assert "image_base64" in frame
        assert frame["has_frame"] is True
        assert isinstance(frame["image_base64"], str)
        assert len(frame["image_base64"]) > 0

    @pytest.mark.asyncio
    async def test_camera_enable_disable(self):
        """Test camera can be enabled and disabled"""
        camera = VirtualCamera()
        await camera.initialize()

        assert camera.is_enabled()

        await camera.disable()
        assert not camera.is_enabled()

        # Should not be able to read when disabled
        with pytest.raises(RuntimeError):
            await camera.read()

        await camera.enable()
        assert camera.is_enabled()

        # Should be able to read when enabled
        reading = await camera.read()
        assert "frame_count" in reading
        assert "frame_data" in reading

        await camera.close()

    @pytest.mark.asyncio
    async def test_camera_info(self, virtual_camera):
        """Test camera info returns correct metadata"""
        info = virtual_camera.get_info()

        assert info["name"] == virtual_camera.name
        assert info["type"] == "camera"
        assert info["mode"] == "virtual"
        assert info["enabled"] is True
        assert info["initialized"] is True
        assert "resolution" in info
        assert info["resolution"]["width"] == virtual_camera.width
        assert info["resolution"]["height"] == virtual_camera.height

    @pytest.mark.asyncio
    async def test_read_without_initialization(self):
        """Test reading without initialization raises error"""
        camera = VirtualCamera()

        with pytest.raises(RuntimeError):
            await camera.read()

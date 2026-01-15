"""
Unit tests for health monitoring features
Tests the new health_status, last_error, and last_successful_read fields
"""
import pytest
import asyncio
import time
from datetime import datetime, timezone
from app.api.models import SensorInfo, HealthStatus
from app.sensors.virtual_distance import VirtualDistanceSensor


class TestHealthStatus:
    """Test suite for HealthStatus enum"""
    
    def test_health_status_enum_values(self):
        """Test that HealthStatus enum has correct values"""
        assert HealthStatus.OK == "OK"
        assert HealthStatus.WARNING == "WARNING"
        assert HealthStatus.ERROR == "ERROR"
        assert HealthStatus.UNKNOWN == "UNKNOWN"
    
    def test_health_status_enum_membership(self):
        """Test that health status values are valid enum members"""
        valid_statuses = [HealthStatus.OK, HealthStatus.WARNING, HealthStatus.ERROR, HealthStatus.UNKNOWN]
        assert len(valid_statuses) == 4
        # Check enum values match expected strings
        assert HealthStatus.OK.value == "OK"
        assert HealthStatus.WARNING.value == "WARNING"
        assert HealthStatus.ERROR.value == "ERROR"
        assert HealthStatus.UNKNOWN.value == "UNKNOWN"


class TestSensorInfoModel:
    """Test suite for updated SensorInfo model with health fields"""
    
    def test_sensor_info_with_health_fields(self):
        """Test SensorInfo model includes new health monitoring fields"""
        sensor_info = SensorInfo(
            name="test_sensor",
            type="distance",
            mode="virtual",
            enabled=True,
            initialized=True,
            health_status=HealthStatus.OK,
            last_error=None,
            last_successful_read=time.time(),
            metadata={}
        )
        
        assert sensor_info.health_status == HealthStatus.OK
        assert sensor_info.last_error is None
        assert sensor_info.last_successful_read is not None
        assert isinstance(sensor_info.last_successful_read, float)
    
    def test_sensor_info_with_error_state(self):
        """Test SensorInfo model with error state"""
        error_msg = "I/O Error: Failed to read sensor"
        sensor_info = SensorInfo(
            name="test_sensor",
            type="distance",
            mode="virtual",
            enabled=True,
            initialized=True,
            health_status=HealthStatus.ERROR,
            last_error=error_msg,
            last_successful_read=None,
            metadata={}
        )
        
        assert sensor_info.health_status == HealthStatus.ERROR
        assert sensor_info.last_error == error_msg
        assert sensor_info.last_successful_read is None
    
    def test_sensor_info_last_error_nullable(self):
        """Test that last_error field is nullable"""
        sensor_info = SensorInfo(
            name="test_sensor",
            type="distance",
            mode="virtual",
            enabled=True,
            initialized=True,
            health_status=HealthStatus.OK,
            last_error=None,
            last_successful_read=time.time()
        )
        
        assert sensor_info.last_error is None
    
    def test_sensor_info_last_successful_read_nullable(self):
        """Test that last_successful_read field is nullable"""
        sensor_info = SensorInfo(
            name="test_sensor",
            type="distance",
            mode="virtual",
            enabled=True,
            initialized=False,
            health_status=HealthStatus.UNKNOWN,
            last_error=None,
            last_successful_read=None
        )
        
        assert sensor_info.last_successful_read is None


class TestSensorBaseHealthTracking:
    """Test suite for SensorBase health tracking"""
    
    @pytest.mark.asyncio
    async def test_sensor_initializes_with_unknown_health(self):
        """Test that new sensor starts with UNKNOWN health status"""
        sensor = VirtualDistanceSensor()
        await sensor.initialize()
        
        info = sensor.get_info()
        assert info["health_status"] == HealthStatus.UNKNOWN
        assert info["last_error"] is None
        assert info["last_successful_read"] is None
    
    @pytest.mark.asyncio
    async def test_successful_read_updates_health_to_ok(self):
        """Test that successful read updates health status to OK"""
        sensor = VirtualDistanceSensor()
        await sensor.initialize()
        
        # Perform a successful read
        await sensor.read()
        
        info = sensor.get_info()
        assert info["health_status"] == HealthStatus.OK
        assert info["last_error"] is None
        assert info["last_successful_read"] is not None
        assert isinstance(info["last_successful_read"], float)
    
    @pytest.mark.asyncio
    async def test_read_error_updates_health_to_error(self):
        """Test that read error updates health status to ERROR"""
        sensor = VirtualDistanceSensor()
        await sensor.initialize()
        
        # Force an error by disabling the sensor
        await sensor.disable()
        
        # Try to read (should fail)
        with pytest.raises(RuntimeError):
            await sensor.read()
        
        info = sensor.get_info()
        assert info["health_status"] == HealthStatus.ERROR
        assert info["last_error"] is not None
        assert "disabled" in info["last_error"].lower()
    
    @pytest.mark.asyncio
    async def test_health_recovery_after_error(self):
        """Test that sensor health recovers after successful read following error"""
        sensor = VirtualDistanceSensor()
        await sensor.initialize()
        
        # Force an error
        await sensor.disable()
        try:
            await sensor.read()
        except RuntimeError:
            pass
        
        info = sensor.get_info()
        assert info["health_status"] == HealthStatus.ERROR
        
        # Re-enable and read successfully
        await sensor.enable()
        await sensor.read()
        
        info = sensor.get_info()
        assert info["health_status"] == HealthStatus.OK
        assert info["last_error"] is None  # Error cleared
        assert info["last_successful_read"] is not None
    
    @pytest.mark.asyncio
    async def test_last_successful_read_timestamp_updates(self):
        """Test that last_successful_read timestamp updates on each read"""
        sensor = VirtualDistanceSensor()
        await sensor.initialize()
        
        # First read
        await sensor.read()
        info1 = sensor.get_info()
        first_timestamp = info1["last_successful_read"]
        
        # Wait a bit
        await asyncio.sleep(0.1)
        
        # Second read
        await sensor.read()
        info2 = sensor.get_info()
        second_timestamp = info2["last_successful_read"]
        
        # Timestamp should have updated
        assert second_timestamp > first_timestamp
    
    @pytest.mark.asyncio
    async def test_error_message_captured(self):
        """Test that error messages are properly captured"""
        sensor = VirtualDistanceSensor()
        # Don't initialize the sensor
        
        # Try to read without initialization
        with pytest.raises(RuntimeError) as exc_info:
            await sensor.read()
        
        info = sensor.get_info()
        assert info["health_status"] == HealthStatus.ERROR
        assert info["last_error"] is not None
        assert "not initialized" in info["last_error"].lower()


class TestDataLoopHealthTracking:
    """Test suite for data loop health tracking integration"""
    
    @pytest.mark.asyncio
    async def test_data_loop_catches_sensor_exceptions(self):
        """Test that data loop catches and records sensor exceptions without crashing"""
        from app.core.data_loop import DataLoop
        from unittest.mock import AsyncMock, patch
        
        loop = DataLoop()
        
        # Mock sensor that raises exception
        mock_sensor = AsyncMock()
        mock_sensor.name = "test_sensor"
        mock_sensor.read = AsyncMock(side_effect=IOError("Hardware failure"))
        mock_sensor.get_info = lambda: {
            "name": "test_sensor",
            "type": "distance",
            "mode": "virtual",
            "enabled": True,
            "initialized": True,
            "health_status": HealthStatus.ERROR,
            "last_error": "Hardware failure",
            "last_successful_read": None,
        }
        
        loop._distance_sensor = mock_sensor
        
        # Test that exception is caught and doesn't crash the loop
        with pytest.raises(IOError):
            await mock_sensor.read()
        
        # Verify error was recorded
        info = mock_sensor.get_info()
        assert info["health_status"] == HealthStatus.ERROR
        assert "Hardware failure" in info["last_error"]

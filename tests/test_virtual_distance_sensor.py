"""
Unit tests for virtual distance sensor
Following TDD principles
"""
import pytest
from app.sensors import VirtualDistanceSensor


class TestVirtualDistanceSensor:
    """Test suite for VirtualDistanceSensor"""
    
    @pytest.mark.asyncio
    async def test_sensor_initialization(self):
        """Test sensor can be initialized"""
        sensor = VirtualDistanceSensor()
        assert not sensor.is_enabled()
        
        result = await sensor.initialize()
        assert result is True
        assert sensor.is_enabled()
        
        await sensor.close()
    
    @pytest.mark.asyncio
    async def test_sensor_reading_format(self, virtual_distance_sensor):
        """Test sensor reading returns correct format"""
        reading = await virtual_distance_sensor.read()
        
        assert "distance_mm" in reading
        assert "timestamp" in reading
        assert "sensor" in reading
        assert "unit" in reading
        assert reading["unit"] == "mm"
        assert isinstance(reading["distance_mm"], (int, float))
        assert isinstance(reading["timestamp"], float)
    
    @pytest.mark.asyncio
    async def test_sensor_reading_range(self, virtual_distance_sensor):
        """Test sensor readings are within valid range"""
        for _ in range(10):
            reading = await virtual_distance_sensor.read()
            distance = reading["distance_mm"]
            
            assert virtual_distance_sensor.min_distance <= distance <= virtual_distance_sensor.max_distance
    
    @pytest.mark.asyncio
    async def test_sensor_enable_disable(self):
        """Test sensor can be enabled and disabled"""
        sensor = VirtualDistanceSensor()
        await sensor.initialize()
        
        assert sensor.is_enabled()
        
        await sensor.disable()
        assert not sensor.is_enabled()
        
        # Should not be able to read when disabled
        with pytest.raises(RuntimeError):
            await sensor.read()
        
        await sensor.enable()
        assert sensor.is_enabled()
        
        # Should be able to read when enabled
        reading = await sensor.read()
        assert "distance_mm" in reading
        
        await sensor.close()
    
    @pytest.mark.asyncio
    async def test_sensor_info(self, virtual_distance_sensor):
        """Test sensor info returns correct metadata"""
        info = virtual_distance_sensor.get_info()
        
        assert info["name"] == virtual_distance_sensor.name
        assert info["type"] == "distance"
        assert info["mode"] == "virtual"
        assert info["enabled"] is True
        assert info["initialized"] is True
        assert "range_mm" in info
    
    @pytest.mark.asyncio
    async def test_read_without_initialization(self):
        """Test reading without initialization raises error"""
        sensor = VirtualDistanceSensor()
        
        with pytest.raises(RuntimeError):
            await sensor.read()
    
    @pytest.mark.asyncio
    async def test_multiple_readings(self, virtual_distance_sensor):
        """Test multiple consecutive readings work correctly"""
        readings = []
        
        for _ in range(5):
            reading = await virtual_distance_sensor.read()
            readings.append(reading)
        
        assert len(readings) == 5
        
        # All readings should have different timestamps
        timestamps = [r["timestamp"] for r in readings]
        assert len(set(timestamps)) == 5
        
        # Distances should vary (with very high probability)
        distances = [r["distance_mm"] for r in readings]
        # At least 2 different values in 5 readings
        assert len(set(distances)) >= 2

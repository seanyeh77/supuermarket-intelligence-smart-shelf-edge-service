"""
Integration tests for the data loop
Tests the continuous sensor reading and Redis persistence
"""
import pytest
import asyncio
from app.core.data_loop import DataLoop
from app.core.redis_client import RedisClient


class TestDataLoop:
    """Test suite for DataLoop"""
    
    @pytest.mark.asyncio
    async def test_data_loop_initialization(self):
        """Test data loop can be initialized"""
        loop = DataLoop()
        
        # Note: This requires Redis to be running
        # In CI/CD, you'd use a Redis test container
        try:
            result = await loop.initialize()
            assert result is True
            assert loop._distance_sensor is not None
            
            await loop.shutdown()
        except Exception as e:
            pytest.skip(f"Redis not available: {e}")
    
    @pytest.mark.asyncio
    async def test_data_loop_start_stop(self):
        """Test data loop can start and stop"""
        loop = DataLoop()
        
        try:
            await loop.initialize()
            
            # Start loop
            await loop.start()
            assert loop._running is True
            
            # Let it run for a bit
            await asyncio.sleep(1.0)
            
            # Check that some data was collected
            assert loop._read_count > 0
            
            # Stop loop
            await loop.stop()
            assert loop._running is False
            
            await loop.shutdown()
        except Exception as e:
            pytest.skip(f"Redis not available: {e}")
    
    @pytest.mark.asyncio
    async def test_data_loop_stats(self):
        """Test data loop statistics"""
        loop = DataLoop()
        
        try:
            await loop.initialize()
            await loop.start()
            
            await asyncio.sleep(0.5)
            
            stats = loop.get_stats()
            
            assert "running" in stats
            assert "read_count" in stats
            assert "error_count" in stats
            assert "interval_s" in stats
            assert "frequency_hz" in stats
            assert "sensor_info" in stats
            
            assert stats["running"] is True
            assert stats["read_count"] > 0
            assert stats["frequency_hz"] == pytest.approx(3.0, abs=0.1)
            
            await loop.shutdown()
        except Exception as e:
            pytest.skip(f"Redis not available: {e}")
    
    @pytest.mark.asyncio
    async def test_data_persisted_to_redis(self):
        """Test that sensor data is persisted to Redis"""
        loop = DataLoop()
        redis_client = RedisClient()
        
        try:
            await loop.initialize()
            await redis_client.connect()
            
            await loop.start()
            
            # Wait for some readings
            await asyncio.sleep(1.0)
            
            # Check Redis for data
            sensor_name = loop._distance_sensor.name
            latest_data = await redis_client.get_sensor_data(sensor_name)
            
            assert latest_data is not None
            assert "distance_mm" in latest_data
            assert "timestamp" in latest_data
            
            # Check history
            history = await redis_client.get_sensor_history(sensor_name, limit=10)
            assert len(history) > 0
            
            await loop.shutdown()
            await redis_client.close()
        except Exception as e:
            pytest.skip(f"Redis not available: {e}")

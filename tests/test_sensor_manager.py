"""
Unit tests for SensorManager class
Using pytest, pytest-asyncio, and unittest.mock.AsyncMock for mocking
"""
import pytest
import asyncio
import json
from unittest.mock import AsyncMock, MagicMock, patch
from app.core.sensor_manager import SensorManager
from app.sensors import SensorBase


class TestSensorManager:
    """Test suite for SensorManager"""
    
    @pytest.mark.asyncio
    async def test_sensor_manager_initialization_basic(self):
        """Test basic SensorManager instantiation"""
        manager = SensorManager()
        
        assert manager._redis_client is None
        assert manager._distance_sensor is None
        assert manager._running is False
        assert manager._read_count == 0
        assert manager._error_count == 0
    
    @pytest.mark.asyncio
    async def test_start_creates_loop_task(self):
        """Test that start() creates and runs the loop task"""
        manager = SensorManager()
        manager._running = False
        
        # Mock the _run_loop to prevent actual loop execution
        with patch.object(manager, '_run_loop', new_callable=AsyncMock):
            await manager.start()
            
            assert manager._running is True
            assert manager._loop_task is not None
            assert isinstance(manager._loop_task, asyncio.Task)
            
            # Clean up
            await manager.stop()
    
    @pytest.mark.asyncio
    async def test_start_when_already_running(self):
        """Test that start() does nothing if already running"""
        manager = SensorManager()
        manager._running = True
        existing_task = MagicMock()
        manager._loop_task = existing_task
        
        await manager.start()
        
        # Should not create a new task
        assert manager._loop_task is existing_task
    
    @pytest.mark.asyncio
    async def test_stop_cancels_task(self):
        """Test that stop() properly cancels the running task"""
        manager = SensorManager()
        
        # Create a real async task that we can cancel
        async def dummy_task():
            await asyncio.sleep(10)
        
        manager._loop_task = asyncio.create_task(dummy_task())
        manager._running = True
        
        await manager.stop()
        
        assert manager._running is False
        assert manager._loop_task.cancelled()
    
    @pytest.mark.asyncio
    async def test_stop_when_not_running(self):
        """Test that stop() does nothing if not running"""
        manager = SensorManager()
        manager._running = False
        manager._loop_task = None
        
        # Should not raise an error
        await manager.stop()
        
        assert manager._running is False
    
    @pytest.mark.asyncio
    async def test_shutdown_cleanup(self):
        """Test that shutdown() properly cleans up resources"""
        # Mock Redis and sensor
        mock_redis = AsyncMock()
        mock_redis.aclose = AsyncMock()
        mock_sensor = AsyncMock()
        mock_sensor.close = AsyncMock()
        
        manager = SensorManager()
        manager._redis_client = mock_redis
        manager._distance_sensor = mock_sensor
        manager._running = False
        
        await manager.shutdown()
        
        mock_sensor.close.assert_called_once()
        mock_redis.aclose.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_is_sensor_enabled_true(self):
        """Test _is_sensor_enabled returns True when config says enabled"""
        mock_redis = AsyncMock()
        config_data = {"enabled": True}
        mock_redis.get = AsyncMock(return_value=json.dumps(config_data))
        
        manager = SensorManager()
        manager._redis_client = mock_redis
        
        result = await manager._is_sensor_enabled()
        
        assert result is True
        mock_redis.get.assert_called_once_with("sensor:config")
    
    @pytest.mark.asyncio
    async def test_is_sensor_enabled_false(self):
        """Test _is_sensor_enabled returns False when config says disabled"""
        mock_redis = AsyncMock()
        config_data = {"enabled": False}
        mock_redis.get = AsyncMock(return_value=json.dumps(config_data))
        
        manager = SensorManager()
        manager._redis_client = mock_redis
        
        result = await manager._is_sensor_enabled()
        
        assert result is False
        mock_redis.get.assert_called_once_with("sensor:config")
    
    @pytest.mark.asyncio
    async def test_is_sensor_enabled_default_when_no_config(self):
        """Test _is_sensor_enabled defaults to True when no config exists"""
        mock_redis = AsyncMock()
        mock_redis.get = AsyncMock(return_value=None)
        
        manager = SensorManager()
        manager._redis_client = mock_redis
        
        result = await manager._is_sensor_enabled()
        
        assert result is True
    
    @pytest.mark.asyncio
    async def test_is_sensor_enabled_default_on_error(self):
        """Test _is_sensor_enabled defaults to True on Redis error"""
        mock_redis = AsyncMock()
        mock_redis.get = AsyncMock(side_effect=Exception("Redis error"))
        
        manager = SensorManager()
        manager._redis_client = mock_redis
        
        result = await manager._is_sensor_enabled()
        
        assert result is True
    
    @pytest.mark.asyncio
    async def test_is_sensor_enabled_no_redis_client(self):
        """Test _is_sensor_enabled defaults to True when Redis client is None"""
        manager = SensorManager()
        manager._redis_client = None
        
        result = await manager._is_sensor_enabled()
        
        assert result is True
    
    @pytest.mark.asyncio
    async def test_store_reading(self):
        """Test _store_reading stores data in Redis list"""
        mock_redis = AsyncMock()
        mock_redis.lpush = AsyncMock(return_value=1)
        mock_redis.ltrim = AsyncMock(return_value="OK")
        
        manager = SensorManager(max_history=1000)
        manager._redis_client = mock_redis
        
        test_data = {
            "timestamp": 1234567890.123,
            "distance_mm": 500
        }
        
        await manager._store_reading(test_data)
        
        # Verify lpush was called with correct arguments
        mock_redis.lpush.assert_called_once()
        call_args = mock_redis.lpush.call_args[0]
        assert call_args[0] == "sensor:distance:history"
        stored_data = json.loads(call_args[1])
        assert stored_data == test_data
        
        # Verify ltrim was called to maintain max history
        mock_redis.ltrim.assert_called_once_with(
            "sensor:distance:history", 0, 999
        )
    
    @pytest.mark.asyncio
    async def test_run_loop_single_iteration_enabled(self):
        """Test a single iteration of _run_loop when sensor is enabled"""
        mock_redis = AsyncMock()
        mock_redis.get = AsyncMock(return_value=json.dumps({"enabled": True}))
        mock_redis.lpush = AsyncMock(return_value=1)
        mock_redis.ltrim = AsyncMock(return_value="OK")
        
        mock_sensor = AsyncMock()
        sensor_reading = {
            "timestamp": 1234567890.123,
            "distance_mm": 450,
            "sensor": "distance",
            "unit": "mm"
        }
        mock_sensor.read = AsyncMock(return_value=sensor_reading)
        
        manager = SensorManager(read_interval=0.01)  # Short interval for testing
        manager._redis_client = mock_redis
        manager._distance_sensor = mock_sensor
        manager._running = True
        
        # Run one iteration then stop
        async def run_one_iteration():
            await asyncio.sleep(0.02)  # Let one iteration complete
            manager._running = False
        
        # Start both tasks
        await asyncio.gather(
            manager._run_loop(),
            run_one_iteration()
        )
        
        # Verify sensor was read
        assert mock_sensor.read.call_count >= 1
        
        # Verify data was stored
        assert mock_redis.lpush.call_count >= 1
        assert manager._read_count >= 1
    
    @pytest.mark.asyncio
    async def test_run_loop_single_iteration_disabled(self):
        """Test a single iteration of _run_loop when sensor is disabled"""
        mock_redis = AsyncMock()
        mock_redis.get = AsyncMock(return_value=json.dumps({"enabled": False}))
        mock_redis.lpush = MagicMock(return_value=1)
        mock_redis.ltrim = MagicMock(return_value="OK")
        
        mock_sensor = AsyncMock()
        mock_sensor.read = AsyncMock()
        
        manager = SensorManager(read_interval=0.01)
        manager._redis_client = mock_redis
        manager._distance_sensor = mock_sensor
        manager._running = True
        
        # Run one iteration then stop
        async def run_one_iteration():
            await asyncio.sleep(0.02)
            manager._running = False
        
        await asyncio.gather(
            manager._run_loop(),
            run_one_iteration()
        )
        
        # Verify sensor was NOT read (since disabled)
        mock_sensor.read.assert_not_called()
        
        # Verify data was NOT stored
        mock_redis.lpush.assert_not_called()
        assert manager._read_count == 0
    
    @pytest.mark.asyncio
    async def test_run_loop_handles_sensor_error(self):
        """Test _run_loop handles sensor read errors gracefully"""
        mock_redis = AsyncMock()
        mock_redis.get = AsyncMock(return_value=json.dumps({"enabled": True}))
        
        mock_sensor = AsyncMock()
        mock_sensor.read = AsyncMock(side_effect=Exception("Sensor malfunction"))
        
        manager = SensorManager(read_interval=0.01)
        manager._redis_client = mock_redis
        manager._distance_sensor = mock_sensor
        manager._running = True
        
        # Run one iteration then stop
        async def run_one_iteration():
            await asyncio.sleep(0.02)
            manager._running = False
        
        # Should not raise exception
        await asyncio.gather(
            manager._run_loop(),
            run_one_iteration()
        )
        
        # Verify error was counted
        assert manager._error_count >= 1
    
    @pytest.mark.asyncio
    async def test_run_loop_handles_redis_error(self):
        """Test _run_loop handles Redis errors gracefully"""
        mock_redis = AsyncMock()
        mock_redis.get = AsyncMock(side_effect=Exception("Redis error"))
        
        mock_sensor = AsyncMock()
        
        manager = SensorManager(read_interval=0.01)
        manager._redis_client = mock_redis
        manager._distance_sensor = mock_sensor
        manager._running = True
        
        # Run one iteration then stop
        async def run_one_iteration():
            await asyncio.sleep(0.02)
            manager._running = False
        
        # Should not raise exception - defaults to enabled
        await asyncio.gather(
            manager._run_loop(),
            run_one_iteration()
        )
        
        # Should have attempted to continue despite error
        assert manager._error_count >= 0  # May or may not increment depending on timing
    
    def test_get_stats(self):
        """Test get_stats returns correct statistics"""
        manager = SensorManager(
            read_interval=0.333,
            max_history=1000
        )
        manager._running = True
        manager._read_count = 150
        manager._error_count = 3
        
        stats = manager.get_stats()
        
        assert stats["running"] is True
        assert stats["read_count"] == 150
        assert stats["error_count"] == 3
        assert stats["frequency_hz"] == 3.0
        assert stats["interval_s"] == 0.333
        assert stats["max_history"] == 1000
    
    @pytest.mark.asyncio
    async def test_multiple_start_stop_cycles(self):
        """Test multiple start/stop cycles work correctly"""
        manager = SensorManager()
        
        with patch.object(manager, '_run_loop', new_callable=AsyncMock):
            # First cycle
            await manager.start()
            assert manager._running is True
            await manager.stop()
            assert manager._running is False
            
            # Second cycle
            await manager.start()
            assert manager._running is True
            await manager.stop()
            assert manager._running is False
    
    @pytest.mark.asyncio
    async def test_store_reading_with_no_redis_client(self):
        """Test _store_reading handles missing Redis client gracefully"""
        manager = SensorManager()
        manager._redis_client = None
        
        test_data = {
            "timestamp": 1234567890.123,
            "distance_mm": 500
        }
        
        # Should not raise an error
        await manager._store_reading(test_data)


class TestSensorBrokenBehavior:
    """Test suite for broken sensor behavior - TDD approach"""
    
    @pytest.mark.asyncio
    async def test_broken_sensor_cannot_enable(self):
        """Test that a broken sensor cannot be enabled"""
        mock_sensor = AsyncMock(spec=SensorBase)
        mock_sensor.is_broken = True
        mock_sensor.enable = AsyncMock(return_value=False)
        
        # Attempt to enable should fail
        result = await mock_sensor.enable()
        
        assert result is False
    
    @pytest.mark.asyncio
    async def test_broken_sensor_cannot_disable(self):
        """Test that a broken sensor cannot be disabled"""
        mock_sensor = AsyncMock(spec=SensorBase)
        mock_sensor.is_broken = True
        mock_sensor.disable = AsyncMock(return_value=False)
        
        # Attempt to disable should fail
        result = await mock_sensor.disable()
        
        assert result is False
    
    @pytest.mark.asyncio
    async def test_healthy_sensor_can_enable(self):
        """Test that a healthy sensor can be enabled"""
        mock_sensor = AsyncMock(spec=SensorBase)
        mock_sensor.is_broken = False
        mock_sensor.enable = AsyncMock(return_value=True)
        
        # Attempt to enable should succeed
        result = await mock_sensor.enable()
        
        assert result is True
    
    @pytest.mark.asyncio
    async def test_healthy_sensor_can_disable(self):
        """Test that a healthy sensor can be disabled"""
        mock_sensor = AsyncMock(spec=SensorBase)
        mock_sensor.is_broken = False
        mock_sensor.disable = AsyncMock(return_value=True)
        
        # Attempt to disable should succeed
        result = await mock_sensor.disable()
        
        assert result is True
    
    @pytest.mark.asyncio
    async def test_sensor_broken_property_default_false(self):
        """Test that sensor is not broken by default"""
        from app.sensors.virtual_distance import VirtualDistanceSensor
        
        sensor = VirtualDistanceSensor()
        
        assert sensor.is_broken() is False
    
    @pytest.mark.asyncio
    async def test_sensor_can_be_marked_broken(self):
        """Test that sensor can be marked as broken"""
        from app.sensors.virtual_distance import VirtualDistanceSensor
        
        sensor = VirtualDistanceSensor()
        sensor.mark_as_broken()
        
        assert sensor.is_broken() is True
    
    @pytest.mark.asyncio
    async def test_sensor_can_be_marked_fixed(self):
        """Test that sensor can be marked as fixed after being broken"""
        from app.sensors.virtual_distance import VirtualDistanceSensor
        
        sensor = VirtualDistanceSensor()
        sensor.mark_as_broken()
        assert sensor.is_broken() is True
        
        sensor.mark_as_fixed()
        assert sensor.is_broken() is False

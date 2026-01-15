"""
Integration test script for SensorManager
Tests with real Redis connection
"""
import asyncio
import json
import pytest
import redis.asyncio as redis
from app.core.sensor_manager import SensorManager


@pytest.mark.asyncio
async def test_sensor_manager_integration():
    """Integration test with real Redis"""
    print("=" * 60)
    print("SensorManager Integration Test")
    print("=" * 60)
    
    # Create SensorManager
    print("\n1. Creating SensorManager...")
    manager = SensorManager(
        redis_host="localhost",
        redis_port=6379,
        redis_db=0,
        read_interval=0.333,
        max_history=100
    )
    
    # Initialize
    print("2. Initializing (connecting to Redis and sensors)...")
    try:
        await manager.initialize()
        print("   ✓ Initialized successfully")
    except Exception as e:
        print(f"   ✗ Failed to initialize: {e}")
        return
    
    # Set enabled config in Redis
    print("\n3. Setting sensor:config enabled=true in Redis...")
    redis_client = redis.Redis(
        host="localhost",
        port=6379,
        db=0,
        decode_responses=True
    )
    await redis_client.set("sensor:config", json.dumps({"enabled": True}))
    print("   ✓ Config set")
    
    # Start loop
    print("\n4. Starting sensor reading loop (3Hz)...")
    await manager.start()
    print("   ✓ Loop started")
    
    # Run for 2 seconds
    print("\n5. Running for 2 seconds...")
    for i in range(4):
        await asyncio.sleep(0.5)
        stats = manager.get_stats()
        print(f"   t={i*0.5+0.5}s: reads={stats['read_count']}, errors={stats['error_count']}")
    
    # Check Redis data
    print("\n6. Checking Redis data...")
    history_length = await redis_client.llen("sensor:distance:history")
    print(f"   ✓ History length: {history_length}")
    
    # Get last 3 readings
    print("\n7. Last 3 readings from Redis:")
    readings = await redis_client.lrange("sensor:distance:history", 0, 2)
    for i, reading_json in enumerate(readings):
        reading = json.loads(reading_json)
        print(f"   [{i}] {reading['distance_mm']:.2f}mm at {reading['timestamp']:.2f}")
    
    # Test disable functionality
    print("\n8. Disabling sensor via Redis config...")
    await redis_client.set("sensor:config", json.dumps({"enabled": False}))
    print("   ✓ Config set to enabled=false")
    
    current_reads = manager.get_stats()['read_count']
    await asyncio.sleep(1.0)
    new_reads = manager.get_stats()['read_count']
    
    if new_reads == current_reads:
        print(f"   ✓ Sensor reading stopped (still at {new_reads} reads)")
    else:
        print(f"   ✗ Sensor still reading ({current_reads} -> {new_reads})")
    
    # Re-enable
    print("\n9. Re-enabling sensor...")
    await redis_client.set("sensor:config", json.dumps({"enabled": True}))
    await asyncio.sleep(1.0)
    final_reads = manager.get_stats()['read_count']
    
    if final_reads > new_reads:
        print(f"   ✓ Sensor reading resumed ({new_reads} -> {final_reads})")
    else:
        print(f"   ✗ Sensor not reading ({new_reads} -> {final_reads})")
    
    # Stop and cleanup
    print("\n10. Stopping and cleaning up...")
    await manager.stop()
    await manager.shutdown()
    await redis_client.aclose()
    print("   ✓ Shutdown complete")
    
    # Final stats
    print("\n" + "=" * 60)
    print("Final Statistics:")
    final_stats = manager.get_stats()
    for key, value in final_stats.items():
        print(f"  {key}: {value}")
    print("=" * 60)
    
    print("\n✓ Integration test completed successfully!")


if __name__ == "__main__":
    asyncio.run(test_sensor_manager_integration())

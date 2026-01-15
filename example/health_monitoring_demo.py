#!/usr/bin/env python3
"""
Demo script to show the health monitoring feature in action
This demonstrates how sensors track their health status and error states
"""

import asyncio
import sys
import os

# Add the src directory to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))

from app.sensors.virtual_distance import VirtualDistanceSensor
from app.api.models import HealthStatus


async def main():
    """Demonstrate health monitoring features"""
    print("=" * 60)
    print("Health Monitoring Demo")
    print("=" * 60)
    
    # Create a sensor
    sensor = VirtualDistanceSensor(name="demo_sensor")
    
    # 1. Initial state - UNKNOWN
    print("\n1. Initial State (before initialization):")
    info = sensor.get_info()
    print(f"   Health Status: {info['health_status']}")
    print(f"   Last Error: {info['last_error']}")
    print(f"   Last Successful Read: {info['last_successful_read']}")
    
    # 2. Try to read before initialization - should error
    print("\n2. Attempting read before initialization:")
    try:
        await sensor.read()
    except RuntimeError as e:
        print(f"   ❌ Error caught: {e}")
    
    info = sensor.get_info()
    print(f"   Health Status: {info['health_status']}")
    print(f"   Last Error: {info['last_error']}")
    
    # 3. Initialize the sensor
    print("\n3. Initializing sensor:")
    await sensor.initialize()
    info = sensor.get_info()
    print(f"   ✅ Sensor initialized")
    print(f"   Health Status: {info['health_status']}")
    
    # 4. Successful read - should update to OK
    print("\n4. Performing successful read:")
    data = await sensor.read()
    print(f"   ✅ Read successful: {data['distance_mm']:.2f}mm")
    
    info = sensor.get_info()
    print(f"   Health Status: {info['health_status']}")
    print(f"   Last Error: {info['last_error']}")
    print(f"   Last Successful Read: {info['last_successful_read']}")
    
    # 5. Disable sensor and try to read - should error
    print("\n5. Disabling sensor and attempting read:")
    await sensor.disable()
    try:
        await sensor.read()
    except RuntimeError as e:
        print(f"   ❌ Error caught: {e}")
    
    info = sensor.get_info()
    print(f"   Health Status: {info['health_status']}")
    print(f"   Last Error: {info['last_error']}")
    
    # 6. Re-enable and recover
    print("\n6. Re-enabling sensor and reading (recovery):")
    await sensor.enable()
    data = await sensor.read()
    print(f"   ✅ Read successful: {data['distance_mm']:.2f}mm")
    
    info = sensor.get_info()
    print(f"   Health Status: {info['health_status']}")
    print(f"   Last Error: {info['last_error']} (cleared on recovery)")
    print(f"   Last Successful Read: {info['last_successful_read']}")
    
    # 7. Multiple successful reads
    print("\n7. Multiple reads to show timestamp updates:")
    for i in range(3):
        await asyncio.sleep(0.1)
        data = await sensor.read()
        info = sensor.get_info()
        print(f"   Read {i+1}: {data['distance_mm']:.2f}mm at {info['last_successful_read']}")
    
    print("\n" + "=" * 60)
    print("Demo Complete!")
    print("\nKey Features Demonstrated:")
    print("✓ Health status tracking (OK, ERROR, UNKNOWN)")
    print("✓ Error message capture")
    print("✓ Last successful read timestamp")
    print("✓ Health recovery after errors")
    print("✓ Real-time hardware status monitoring")
    print("=" * 60)


if __name__ == "__main__":
    asyncio.run(main())

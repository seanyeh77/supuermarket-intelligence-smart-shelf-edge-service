"""
Demo script showing broken sensor behavior
Demonstrates that broken sensors cannot be started or stopped
"""
import asyncio
from app.sensors.virtual_distance import VirtualDistanceSensor


async def main():
    print("=== Broken Sensor Demo ===\n")
    
    # Create a sensor
    sensor = VirtualDistanceSensor(name="DemoSensor")
    await sensor.initialize()
    
    print("1. Testing healthy sensor:")
    print(f"   - Sensor is broken: {sensor.is_broken()}")
    
    # Try to enable a healthy sensor
    result = await sensor.enable()
    print(f"   - Enable result: {result}")
    print(f"   - Sensor is enabled: {sensor.is_enabled()}")
    
    # Try to disable a healthy sensor
    result = await sensor.disable()
    print(f"   - Disable result: {result}")
    print(f"   - Sensor is enabled: {sensor.is_enabled()}\n")
    
    print("2. Mark sensor as broken:")
    sensor.mark_as_broken()
    print(f"   - Sensor is broken: {sensor.is_broken()}")
    print(f"   - Health status: {sensor.get_health_status()}")
    print(f"   - Last error: {sensor.get_last_error()}\n")
    
    print("3. Try to enable broken sensor:")
    result = await sensor.enable()
    print(f"   - Enable result: {result}")
    print(f"   - Sensor is enabled: {sensor.is_enabled()}\n")
    
    print("4. Try to disable broken sensor:")
    result = await sensor.disable()
    print(f"   - Disable result: {result}")
    print(f"   - Sensor is enabled: {sensor.is_enabled()}\n")
    
    print("5. Fix the sensor:")
    sensor.mark_as_fixed()
    print(f"   - Sensor is broken: {sensor.is_broken()}")
    print(f"   - Health status: {sensor.get_health_status()}\n")
    
    print("6. Try to enable fixed sensor:")
    result = await sensor.enable()
    print(f"   - Enable result: {result}")
    print(f"   - Sensor is enabled: {sensor.is_enabled()}\n")
    
    # Clean up
    await sensor.close()
    print("=== Demo Complete ===")


if __name__ == "__main__":
    asyncio.run(main())

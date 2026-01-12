#!/usr/bin/env python3
"""
grpc_client_example.py

Example gRPC client to test the edge service.
Demonstrates how to connect and use the gRPC API.

Author: SeanYeh
Date: December 4, 2025
"""

import grpc
import cv2
import numpy as np
from protos import edge_service_pb2, edge_service_pb2_grpc


def list_sensors(stub):
    """List all available sensors."""
    print("\n=== Listing Sensors ===")
    response = stub.ListSensors(edge_service_pb2.Empty())
    
    for sensor in response.sensors:
        print(f"Sensor: {sensor.sensor_id}")
        print(f"  Available: {sensor.available}")
        print(f"  Enabled: {sensor.enabled}")
        if sensor.sensor_id == "camera":
            print(f"  Streaming: {sensor.streaming}")
        print()


def read_sensor(stub, sensor_id):
    """Read data from a sensor."""
    print(f"\n=== Reading Sensor: {sensor_id} ===")
    request = edge_service_pb2.SensorRequest(sensor_id=sensor_id)
    response = stub.ReadSensor(request)
    
    print(f"Success: {response.success}")
    if response.success:
        print("Data:")
        for key, value in response.data.items():
            print(f"  {key}: {value}")
    else:
        print(f"Error: {response.error}")


def get_single_frame(stub):
    """Get a single frame from the camera."""
    print("\n=== Getting Single Frame ===")
    request = edge_service_pb2.CameraRequest(camera_id=0)
    response = stub.GetCameraFrame(request)
    
    if response.success:
        print(f"Frame captured: {response.width}x{response.height}")
        print(f"Image size: {len(response.image_data)} bytes")
        
        # Decode and display the image
        nparr = np.frombuffer(response.image_data, np.uint8)
        img = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
        
        if img is not None:
            cv2.imshow("gRPC Frame", img)
            cv2.waitKey(1000)  # Show for 1 second
            cv2.destroyAllWindows()
    else:
        print(f"Error: {response.error}")


def stream_frames(stub, duration=5):
    """Stream frames from the camera for a specified duration."""
    print(f"\n=== Streaming Frames for {duration} seconds ===")
    request = edge_service_pb2.CameraRequest(camera_id=0)
    
    import time
    start_time = time.time()
    frame_count = 0
    
    try:
        for response in stub.StreamCameraFrames(request):
            if not response.success:
                print(f"Error: {response.error}")
                break
            
            frame_count += 1
            
            # Decode and display the image
            nparr = np.frombuffer(response.image_data, np.uint8)
            img = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
            
            if img is not None:
                cv2.imshow("gRPC Stream", img)
                if cv2.waitKey(1) & 0xFF == ord('q'):
                    break
            
            # Check if duration elapsed
            if time.time() - start_time > duration:
                break
        
        cv2.destroyAllWindows()
        elapsed = time.time() - start_time
        fps = frame_count / elapsed
        print(f"Received {frame_count} frames in {elapsed:.2f}s ({fps:.2f} FPS)")
        
    except KeyboardInterrupt:
        print("\nStream interrupted by user")
        cv2.destroyAllWindows()


def enable_sensor(stub, sensor_id):
    """Enable a sensor."""
    print(f"\n=== Enabling Sensor: {sensor_id} ===")
    request = edge_service_pb2.SensorControl(sensor_id=sensor_id)
    response = stub.EnableSensor(request)
    
    print(f"Success: {response.success}")
    print(f"Message: {response.message}")


def disable_sensor(stub, sensor_id):
    """Disable a sensor."""
    print(f"\n=== Disabling Sensor: {sensor_id} ===")
    request = edge_service_pb2.SensorControl(sensor_id=sensor_id)
    response = stub.DisableSensor(request)
    
    print(f"Success: {response.success}")
    print(f"Message: {response.message}")


def start_camera_streaming(stub):
    """Start camera streaming mode."""
    print("\n=== Starting Camera Stream ===")
    request = edge_service_pb2.CameraStreamControl(camera_id=0)
    response = stub.StartCameraStream(request)
    
    print(f"Success: {response.success}")
    print(f"Message: {response.message}")


def stop_camera_streaming(stub):
    """Stop camera streaming mode."""
    print("\n=== Stopping Camera Stream ===")
    request = edge_service_pb2.CameraStreamControl(camera_id=0)
    response = stub.StopCameraStream(request)
    
    print(f"Success: {response.success}")
    print(f"Message: {response.message}")


def main():
    """Main function demonstrating gRPC client usage."""
    # Connect to gRPC server
    server_address = "localhost:50051"
    print(f"Connecting to gRPC server at {server_address}...")
    
    with grpc.insecure_channel(server_address) as channel:
        stub = edge_service_pb2_grpc.EdgeServiceStub(channel)
        
        try:
            # Demo 1: List all sensors
            list_sensors(stub)
            
            # Demo 2: Read VL53L0X sensor
            read_sensor(stub, "vl53l0x")
            
            # Demo 3: Get a single camera frame
            get_single_frame(stub)
            
            # Demo 4: Stream camera frames for 5 seconds
            # Uncomment to test streaming
            # stream_frames(stub, duration=5)
            
            # Demo 5: Control camera streaming
            # start_camera_streaming(stub)
            # import time
            # time.sleep(2)
            # stop_camera_streaming(stub)
            
            # Demo 6: Enable/disable sensors
            # disable_sensor(stub, "camera")
            # enable_sensor(stub, "camera")
            
        except grpc.RpcError as e:
            print(f"gRPC Error: {e.code()} - {e.details()}")
        except KeyboardInterrupt:
            print("\nClient interrupted by user")


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""
gRPC Server Implementation for Edge Service

Provides remote access to camera and sensor functionality via gRPC.
Note: This is legacy code - consider integrating with SensorManager.

Author: SeanYeh
Updated: January 12, 2026
"""

import grpc
from concurrent import futures
import time
import cv2
import threading
import logging
from typing import Iterator
from grpc_reflection.v1alpha import reflection

# Import generated protobuf code
import protos.edge_service_pb2 as edge_service_pb2
import protos.edge_service_pb2_grpc as edge_service_pb2_grpc

# TODO: Update to use app.sensors and app.core.sensor_manager
# from app.sensors import create_camera, create_distance_sensor
# from app.core import get_sensor_manager


class EdgeServiceServicer(edge_service_pb2_grpc.EdgeServiceServicer):
    """Implementation of EdgeService gRPC service."""

    def __init__(self, sensor_controller: SensorController, logger: logging.Logger):
        self.sensor_controller = sensor_controller
        self.logger = logger

    def _get_camera(self):
        """Helper to get camera sensor."""
        return self.sensor_controller.get_sensor_instance("camera")

    def GetCameraFrame(self, request, context):
        """Get a single frame from the camera."""
        self.logger.info("gRPC: GetCameraFrame called")
        
        cam = self._get_camera()
        if not cam:
            return edge_service_pb2.CameraFrame(
                success=False,
                error="Camera not found"
            )

        if not cam.is_enabled:
            return edge_service_pb2.CameraFrame(
                success=False,
                error="Camera is disabled"
            )

        # Read frame
        data = cam.read()
        
        if not data.get("success", False):
            return edge_service_pb2.CameraFrame(
                success=False,
                error=data.get("error", "Failed to capture frame")
            )

        # Encode frame as JPEG
        frame = data.get("frame")
        if frame is None:
            return edge_service_pb2.CameraFrame(
                success=False,
                error="No frame data"
            )

        _, buffer = cv2.imencode('.jpg', frame)
        image_bytes = buffer.tobytes()

        return edge_service_pb2.CameraFrame(
            success=True,
            image_data=image_bytes,
            width=data.get("width", 0),
            height=data.get("height", 0),
            timestamp=int(time.time() * 1000)
        )

    def StreamCameraFrames(self, request, context):
        """Stream camera frames continuously."""
        self.logger.info("gRPC: StreamCameraFrames called")
        
        cam = self._get_camera()
        if not cam:
            yield edge_service_pb2.CameraFrame(
                success=False,
                error="Camera not found"
            )
            return

        if not cam.is_enabled:
            yield edge_service_pb2.CameraFrame(
                success=False,
                error="Camera is disabled"
            )
            return

        # Enable streaming if not already
        was_streaming = cam.is_streaming
        if not was_streaming:
            try:
                cam.set_streaming(True)
            except Exception as e:
                yield edge_service_pb2.CameraFrame(
                    success=False,
                    error=f"Failed to start streaming: {str(e)}"
                )
                return

        try:
            while context.is_active():
                data = cam.read()
                
                if not data.get("success", False):
                    yield edge_service_pb2.CameraFrame(
                        success=False,
                        error=data.get("error", "Failed to capture frame")
                    )
                    time.sleep(0.1)
                    continue

                frame = data.get("frame")
                if frame is not None:
                    _, buffer = cv2.imencode('.jpg', frame)
                    image_bytes = buffer.tobytes()

                    yield edge_service_pb2.CameraFrame(
                        success=True,
                        image_data=image_bytes,
                        width=data.get("width", 0),
                        height=data.get("height", 0),
                        timestamp=int(time.time() * 1000)
                    )

                # Control frame rate (~30 FPS)
                time.sleep(0.033)

        finally:
            # Restore streaming state if we changed it
            if not was_streaming and cam.is_streaming:
                cam.set_streaming(False)

    def StartCameraStream(self, request, context):
        """Start camera streaming mode."""
        self.logger.info("gRPC: StartCameraStream called")
        
        cam = self._get_camera()
        if not cam:
            return edge_service_pb2.StatusResponse(
                success=False,
                message="Camera not found",
                sensor_id="camera"
            )

        try:
            cam.set_streaming(True)
            return edge_service_pb2.StatusResponse(
                success=True,
                message="Camera streaming started",
                sensor_id="camera"
            )
        except Exception as e:
            return edge_service_pb2.StatusResponse(
                success=False,
                message=f"Failed to start streaming: {str(e)}",
                sensor_id="camera"
            )

    def StopCameraStream(self, request, context):
        """Stop camera streaming mode."""
        self.logger.info("gRPC: StopCameraStream called")
        
        cam = self._get_camera()
        if not cam:
            return edge_service_pb2.StatusResponse(
                success=False,
                message="Camera not found",
                sensor_id="camera"
            )

        try:
            cam.set_streaming(False)
            return edge_service_pb2.StatusResponse(
                success=True,
                message="Camera streaming stopped",
                sensor_id="camera"
            )
        except Exception as e:
            return edge_service_pb2.StatusResponse(
                success=False,
                message=f"Failed to stop streaming: {str(e)}",
                sensor_id="camera"
            )

    def ListSensors(self, request, context):
        """List all available sensors and their status."""
        self.logger.info("gRPC: ListSensors called")
        
        sensors = []
        for sensor_id in self.sensor_controller.get_sensors_name():
            sensor = self.sensor_controller.get_sensor_instance(sensor_id)
            available = self.sensor_controller.is_sensor_available(sensor_id)
            
            if sensor:
                sensor_info = edge_service_pb2.SensorInfo(
                    sensor_id=sensor_id,
                    available=available,
                    enabled=sensor.is_enabled,
                    streaming=sensor.is_streaming if sensor_id == "camera" else False
                )
                sensors.append(sensor_info)

        return edge_service_pb2.SensorList(sensors=sensors)

    def ReadSensor(self, request, context):
        """Read data from a specific sensor."""
        self.logger.info(f"gRPC: ReadSensor called for {request.sensor_id}")
        
        sensor = self.sensor_controller.get_sensor_instance(request.sensor_id)
        if not sensor:
            return edge_service_pb2.SensorData(
                success=False,
                sensor_id=request.sensor_id,
                error="Sensor not found"
            )

        data = sensor.read()
        
        # Convert data to string dictionary (remove binary data)
        string_data = {}
        for key, value in data.items():
            if key == "frame":  # Skip frame data
                continue
            string_data[key] = str(value)

        return edge_service_pb2.SensorData(
            success=data.get("success", False),
            sensor_id=request.sensor_id,
            data=string_data,
            error=data.get("error", "")
        )

    def EnableSensor(self, request, context):
        """Enable a sensor."""
        self.logger.info(f"gRPC: EnableSensor called for {request.sensor_id}")
        
        sensor = self.sensor_controller.get_sensor_instance(request.sensor_id)
        if not sensor:
            return edge_service_pb2.StatusResponse(
                success=False,
                message="Sensor not found",
                sensor_id=request.sensor_id
            )

        try:
            sensor.enable()
            return edge_service_pb2.StatusResponse(
                success=True,
                message=f"Sensor {request.sensor_id} enabled",
                sensor_id=request.sensor_id
            )
        except Exception as e:
            return edge_service_pb2.StatusResponse(
                success=False,
                message=f"Failed to enable sensor: {str(e)}",
                sensor_id=request.sensor_id
            )

    def DisableSensor(self, request, context):
        """Disable a sensor."""
        self.logger.info(f"gRPC: DisableSensor called for {request.sensor_id}")
        
        sensor = self.sensor_controller.get_sensor_instance(request.sensor_id)
        if not sensor:
            return edge_service_pb2.StatusResponse(
                success=False,
                message="Sensor not found",
                sensor_id=request.sensor_id
            )

        try:
            sensor.disable()
            return edge_service_pb2.StatusResponse(
                success=True,
                message=f"Sensor {request.sensor_id} disabled",
                sensor_id=request.sensor_id
            )
        except Exception as e:
            return edge_service_pb2.StatusResponse(
                success=False,
                message=f"Failed to disable sensor: {str(e)}",
                sensor_id=request.sensor_id
            )


def serve_grpc(sensor_controller: SensorController, logger: logging.Logger, host="0.0.0.0", port=50051):
    """Start the gRPC server."""
    server = grpc.server(futures.ThreadPoolExecutor(max_workers=10))
    edge_service_pb2_grpc.add_EdgeServiceServicer_to_server(
        EdgeServiceServicer(sensor_controller, logger),
        server
    )
    
    # Enable reflection
    try:
        service_name = edge_service_pb2.DESCRIPTOR.services_by_name['EdgeService'].full_name
        SERVICE_NAMES = (
            service_name,
            reflection.SERVICE_NAME,
        )
        reflection.enable_server_reflection(SERVICE_NAMES, server)
        logger.info(f"gRPC Reflection enabled for services: {SERVICE_NAMES}")
    except Exception as e:
        logger.error(f"Failed to enable gRPC reflection: {e}")

    server.add_insecure_port(f"{host}:{port}")
    server.start()
    
    logger.info(f"gRPC server started on {host}:{port}")
    
    return server


def start_grpc_server_thread(sensor_controller: SensorController, logger: logging.Logger, host="0.0.0.0", port=50051):
    """Start gRPC server in a separate thread."""
    def run_server():
        server = serve_grpc(sensor_controller, logger, host, port)
        try:
            server.wait_for_termination()
        except KeyboardInterrupt:
            logger.info("gRPC server interrupted")
            server.stop(0)
    
    thread = threading.Thread(target=run_server, daemon=True, name="gRPC-Server")
    thread.start()
    logger.info("gRPC server thread started")
    return thread

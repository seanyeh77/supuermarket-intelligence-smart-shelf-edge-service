#!/usr/bin/env python3
"""
web_app.py
Author: SeanYeh
"""

import threading
from flask import Flask, Response, render_template, jsonify, request
from flask_socketio import SocketIO
from Senser.SensorBase import SensorController


def create_app(sensor_controller: SensorController):
    app = Flask(__name__)
    socketio = SocketIO(app, async_mode="threading")

    # --- Helper ---
    def get_cam():
        """Safely get camera sensor."""
        return sensor_controller.get_sensor_instance("camera")

    # --- Video Stream ---
    @app.route("/video_feed")
    def video_feed():
        """
        MJPEG Stream.
        Implicitly: You probably want to START streaming if user hits this?
        Requirement says: "When camera receives stream request, then stream."
        """
        cam = get_cam()
        if not cam:
            return "Camera missing", 500

        if not cam.is_enabled:
            return "Camera disabled", 403

        # Auto-start streaming logic (Optional, but user friendly)
        if not cam.is_streaming:
            cam.set_streaming(True)

        return Response(
            cam.generate_mjpeg(), mimetype="multipart/x-mixed-replace; boundary=frame"
        )

    # --- API: General Sensor Management ---

    @app.route("/api/sensors", methods=["GET"])
    def list_sensors():
        """List all sensors and their states."""
        status = {}
        # We can iterate known IDs or stored ones.
        # Assuming we know 'camera' and 'vl53l0x' are potential ids
        for sid in sensor_controller.get_sensors_name():
            sensor = sensor_controller.get_sensor_instance(sid)
            avail = sensor_controller.is_sensor_available(sid)
            if not sensor:
                status[sid] = {"available": False}
            else:
                info = {
                    "available": avail,
                    "enabled": sensor.is_enabled,
                }
                if sid == "camera":
                    info["streaming"] = sensor.is_streaming
                status[sid] = info
        return jsonify(status)

    @app.route("/api/sensors/<sid>/enable", methods=["POST"])
    def enable_sensor(sid):
        """Master Switch ON."""
        sensor = sensor_controller.get_sensor_instance(sid)
        if not sensor:
            return jsonify({"error": "Sensor not found"}), 404
        sensor.enable()
        return jsonify({"status": "enabled", "id": sid})

    @app.route("/api/sensors/<sid>/disable", methods=["POST"])
    def disable_sensor(sid):
        """Master Switch OFF (Power Cut)."""
        sensor = sensor_controller.get_sensor_instance(sid)
        if not sensor:
            return jsonify({"error": "Sensor not found"}), 404
        sensor.disable()
        return jsonify({"status": "disabled", "id": sid})

    @app.route("/api/sensors/<sid>/read", methods=["GET"])
    def read_sensor(sid):
        """
        One-off read.
        If Camera + Not Streaming -> Opens, Snaps, Closes.
        If Camera + Streaming -> Returns current stream frame.
        """
        sensor = sensor_controller.get_sensor_instance(sid)
        if not sensor:
            return jsonify({"error": "Sensor not found"}), 404

        # Note: Returning raw image bytes in JSON is bad.
        # For camera, we usually return metadata here, or base64 (slow).
        # For other sensors, we return data.

        data = sensor.read()

        # Process frame for JSON response (don't send heavy binary)
        if "frame" in data:
            del data["frame"]  # Remove numpy array
            data["info"] = "Frame captured (binary data hidden)"

        return jsonify(data)

    # --- API: Camera Specific ---

    @app.route("/api/camera/stream/start", methods=["POST"])
    def start_camera_stream():
        """Explicitly switch camera to streaming mode (Keep Open)."""
        cam = get_cam()
        if not cam:
            return jsonify({"error": "No camera"}), 404

        try:
            cam.set_streaming(True)
            return jsonify({"status": "streaming_started"})
        except Exception as e:
            return jsonify({"error": str(e)}), 500

    @app.route("/api/camera/stream/stop", methods=["POST"])
    def stop_camera_stream():
        """Explicitly switch camera to on-demand mode (Close)."""
        cam = get_cam()
        if not cam:
            return jsonify({"error": "No camera"}), 404

        try:
            cam.set_streaming(False)
            return jsonify({"status": "streaming_stopped"})
        except Exception as e:
            return jsonify({"error": str(e)}), 500

    return app, socketio

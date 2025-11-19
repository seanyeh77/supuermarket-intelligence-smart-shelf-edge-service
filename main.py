#!/usr/bin/env python3
"""
main.py

Main entry point for the headless gaze tracker web server.
Orchestrates camera initialization, tracker setup, and web server startup.

This script runs as a Flask web server and streams MJPEG video to browsers
at http://<ip>:8080. No X11/cv2.imshow required.

Features:
- Dynamic wall-z distance using VL53L0X sensor (optional)

Author: SeanYeh
Date: November 7, 2025
"""

import os
import sys
import argparse
from dotenv import load_dotenv

from web_app import create_app
import logging
from logger import ApplicationLogger
from Senser.Camera import CameraSensor
from Senser.VL53L0XSensor import VL53L0XSensor
from Senser.SensorBase import SensorController


def run_server(app, socketio, logger : logging.Logger, host="0.0.0.0", port=8080):
    """
    Start the Flask web server with SocketIO support.

    Args:
        app: Flask application instance
        socketio: SocketIO instance
        host: Host IP address to bind to (default: 0.0.0.0 for all interfaces)
        port: Port number to listen on (default: 8080)
    """
    logger.info("Starting Flask web server with WebSocket support...")
    logger.info(f"Access the video feed at: http://{host}:{port}")
    logger.info(f"Or from another device: http://<this-machine-ip>:{port}")

    try:
        # Start Flask server with SocketIO (this blocks until interrupted)
        socketio.run(app, host=host, port=port, debug=False, allow_unsafe_werkzeug=True)
    except KeyboardInterrupt:
        logger.info("Server interrupted by user")


def main():
    """
    Main function to run the headless gaze tracker web server.
    Orchestrates the initialization and startup of all components.
    """

    if os.path.exists(".env"):
        load_dotenv(".env")
        print("Loaded configuration from .env file")
    else:
        print(".env file not found, using environment variables or defaults")

    level = os.getenv("LOG_LEVEL", "INFO").upper()
    logger : logging.Logger = ApplicationLogger(level=level).get_logger()

    # Parse command-line arguments
    parser = argparse.ArgumentParser(
        description="Direct Gaze Tracker with OpenSeeFace - Headless Web Server",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    args = parser.parse_args()

    # log the parsed arguments
    logger.info(f"Parsed arguments: {args}")

    logger.info("Direct OpenSeeFace Gaze Tracker - Headless Web Server")
    
    # Get configuration from environment variables
    host = os.getenv("APPLICATION_HOST", "0.0.0.0")
    port = int(os.getenv("APPLICATION_PORT", "8080"))
    
    logger.info(f"Web server will start at http://{host}:{port}")

    # Initialize SensorController
    sensor_controller = SensorController(logger=logger)

    width = 640
    height = 480
    camera_id = 0

    vl53l0x_interval = 0.3
    camera_retry_interval = 5
    
    logger.info("Initializing camera sensor...")
    camera_success = sensor_controller.add_sensor(
        "camera", CameraSensor, width=width, height=height, camera_id=camera_id
    )

    logger.info("Initializing VL53L0X distance sensor...")
    vl53l0x_success = sensor_controller.add_sensor("vl53l0x", VL53L0XSensor)

    sensor_controller.start_sensor_thread("camera", interval=camera_retry_interval)
    sensor_controller.start_sensor_thread("vl53l0x", interval=vl53l0x_interval)

    if camera_success:
        logger.info("Camera initialized successfully.")
    else:
        logger.error("Camera initialization failed. Exiting.")
    if vl53l0x_success:
        logger.info("VL53L0X sensor detected and initialized successfully.")
    else:
        logger.warning("VL53L0X sensor initialization failed or disabled.")

    # Pass controller, NOT just camera
    app, socketio = create_app(sensor_controller)

    run_server(app, socketio, logger, host=host, port=port)

    return 0


if __name__ == "__main__":
    sys.exit(main())

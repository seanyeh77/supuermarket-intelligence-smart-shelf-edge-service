import cv2
import numpy as np
import threading
import time
from typing import Dict, Any, Optional, Callable
from Senser.SensorBase import BaseSensor


class CameraObject:
    """Handles the raw OpenCV VideoCapture interaction."""

    def __init__(self, camera_id=0, width=640, height=480):
        self.camera_id = camera_id
        self.requested_width = width
        self.requested_height = height
        self.cap: Optional[cv2.VideoCapture] = None
        self.lock = threading.Lock()

    def is_opened(self):
        return self.cap is not None and self.cap.isOpened()

    def open(self):
        """Opens the camera hardware."""
        with self.lock:
            if self.is_opened():
                return

            self.cap = cv2.VideoCapture(self.camera_id)
            if not self.cap.isOpened():
                raise RuntimeError(f"Failed to open webcam {self.camera_id}")

            self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, self.requested_width)
            self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, self.requested_height)
            # Warm up
            self.cap.read()

    def close(self):
        """Releases the camera hardware."""
        with self.lock:
            if self.cap:
                self.cap.release()
                self.cap = None

    def read_frame(self):
        """Reads a single frame. Assumes camera is open."""
        if not self.is_opened():
            return False, None
        return self.cap.read()


class CameraSensor(BaseSensor):
    name = "camera"
    default_interval = 0.03  # ~30 FPS when streaming

    def __init__(self, width=640, height=480, camera_id=0):
        super().__init__()
        self.camera = CameraObject(camera_id, width, height)
        self._streaming_mode = False  # Logic state: Are we streaming?
        self._latest_frame = None  # Cache for streaming mode
        self._frame_lock = threading.Lock()

    def enable(self) -> None:
        super().enable()
        # Enabling doesn't open camera, just allows operations

    def disable(self) -> None:
        self._streaming_mode = False
        super().disable()

    def set_streaming(self, active: bool) -> None:
        """Toggle streaming mode.
        If True: Keep camera open.
        If False: Allow camera to close.
        """
        if not self.is_enabled:
            if active:
                # Cannot start streaming when disabled
                raise RuntimeError("Cannot start streaming: Camera is disabled")
            else:
                # Stopping streaming when disabled is safe (no-op)
                self._streaming_mode = False
                return

        self._streaming_mode = active
        if active:
            try:
                self.camera.open()
            except Exception as e:
                self._streaming_mode = False
                raise e
        else:
            # If we were streaming, close it now
            self.camera.close()

    @property
    def is_streaming(self) -> bool:
        return self._streaming_mode

    def read(self) -> Dict[str, Any]:
        """
        Smart read:
        - If Disabled: Error.
        - If Streaming: Return cached frame (instant).
        - If On-Demand: Open -> Capture -> Close.
        """
        if not self.is_enabled:
            return {"success": False, "error": "Camera disabled"}

        frame = None
        success = False

        if self._streaming_mode:
            # --- STREAMING PATH ---
            # In streaming mode, the run_loop (thread) is constantly updating _latest_frame
            # But since read() is called BY run_loop, we need to actually capture here
            # Wait, strictly speaking, run_loop calls read().

            # If caller is external (API) trying to get a frame while streaming:
            if threading.current_thread().name != "SensorThread-camera":
                with self._frame_lock:
                    if self._latest_frame is not None:
                        return self._pack_result(True, self._latest_frame)
                    # If no frame yet, fall through to capture (rare race condition)

            # Capture from kept-open camera
            if not self.camera.is_opened():
                self.camera.open()  # Recovery

            success, frame = self.camera.read_frame()
            if success:
                with self._frame_lock:
                    self._latest_frame = frame.copy()

        else:
            # --- ON-DEMAND PATH (Power Save) ---
            # Open -> Capture -> Close
            try:
                self.camera.open()
                success, frame = self.camera.read_frame()
            except Exception as e:
                return {"success": False, "error": f"Camera open failed: {str(e)}"}
            finally:
                if self.camera.is_opened():
                    self.camera.close()  # IMMEDIATE CLOSE for power saving

        return self._pack_result(success, frame)

    def _pack_result(self, success, frame):
        if not success or frame is None:
            return {
                "success": False,
                "width": 0,
                "height": 0,
                "error": "Capture failed",
            }
        return {
            "success": True,
            "frame": frame,
            "width": frame.shape[1],
            "height": frame.shape[0],
        }

    def is_available(self) -> bool:
        """Check if the camera hardware is available."""
        try:
            if self.camera is not None and self.camera.is_opened():
                ret, _ = self.camera.read()
                return ret
            elif self.camera is not None and not self.camera.is_opened():
                self.camera.open()
                success, frame = self.camera.read_frame()
                self.camera.close()
                return success
            else:
                return False
        except Exception:
            return False

    # Override run_loop to optimize logic
    def run_loop(self, update_callback : Callable[[Dict[str, Any]], None], stop_event : threading.Event, interval=None):
        """
        Specific loop logic:
        - If Streaming: Run fast loop, keep capturing.
        - If On-Demand: DO NOTHING in the loop! Wait for external read() calls.
        """
        while not stop_event.is_set():
            if not self.is_enabled:
                stop_event.wait(1.0)
                continue

            if self._streaming_mode:
                # Active streaming capture
                data = self.read()  # This keeps camera open and updates cache
                update_callback(data)
                stop_event.wait(self.default_interval)  # ~30 FPS
            else:
                # Idle mode - do not poll camera!
                # Just wait. External API calls to read() will handle open/close.
                stop_event.wait(0.5)

    def generate_mjpeg(self):
        """Generator for Flask video feed."""
        while True:
            # Strict check: Must be enabled AND streaming
            if not self.is_enabled or not self._streaming_mode:
                # Yield a blank or placeholder frame? Or just wait.
                time.sleep(0.5)
                continue

            with self._frame_lock:
                if self._latest_frame is None:
                    time.sleep(0.01)
                    continue
                frame = self._latest_frame.copy()

            (flag, encoded) = cv2.imencode(".jpg", frame)
            if not flag:
                continue

            yield (
                b"--frame\r\n"
                b"Content-Type: image/jpeg\r\n\r\n" + bytearray(encoded) + b"\r\n"
            )

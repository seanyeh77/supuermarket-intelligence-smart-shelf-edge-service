"""
Real Camera Sensor Implementation
Hardware implementation using OpenCV
"""
import logging
import asyncio
import base64
from typing import Dict, Any, Optional, TYPE_CHECKING
import threading
from .base import SensorBase

if TYPE_CHECKING:
    import cv2

logger = logging.getLogger(__name__)


class CameraHardware:
    """
    Handles the raw OpenCV VideoCapture interaction
    Thread-safe wrapper for camera hardware
    """
    
    def __init__(self, camera_id: int = 0, width: int = 640, height: int = 480):
        """
        Initialize camera hardware wrapper
        
        Args:
            camera_id: Camera device ID (0 for default camera)
            width: Requested frame width
            height: Requested frame height
        """
        self.camera_id = camera_id
        self.requested_width = width
        self.requested_height = height
        self.cap: Optional['cv2.VideoCapture'] = None
        self.lock = threading.Lock()
    
    def is_opened(self) -> bool:
        """Check if camera is currently open"""
        return self.cap is not None and self.cap.isOpened()

    def open(self) -> bool:
        """
        Open the camera hardware
        
        Returns:
            True if successful, False otherwise
        """
        with self.lock:
            if self.is_opened():
                return True
            
            try:
                import cv2
                
                self.cap = cv2.VideoCapture(self.camera_id)
                if not self.cap.isOpened():
                    logger.error(f"Failed to open camera {self.camera_id}")
                    return False
                
                # Set camera properties
                self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, self.requested_width)
                self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, self.requested_height)
                
                # Warm up camera
                self.cap.read()
                
                logger.info(f"Camera {self.camera_id} opened successfully")
                return True
                
            except Exception as e:
                logger.error(f"Error opening camera: {e}")
                return False
    
    def close(self) -> None:
        """Release camera hardware"""
        with self.lock:
            if self.cap is not None:
                try:
                    self.cap.release()
                    logger.info(f"Camera {self.camera_id} closed")
                except Exception as e:
                    logger.error(f"Error closing camera: {e}")
                finally:
                    self.cap = None
    
    def read_frame(self) -> tuple:
        """
        Read a single frame from camera
        
        Returns:
            Tuple of (success: bool, frame: numpy.ndarray or None)
        """
        if not self.is_opened():
            return False, None
        
        try:
            with self.lock:
                if self.cap is not None:
                    return self.cap.read()
                return False, None
        except Exception as e:
            logger.error(f"Error reading frame: {e}")
            return False, None


class RealCamera(SensorBase):
    """
    Real camera sensor implementation using OpenCV
    Supports both streaming and on-demand capture modes
    """
    
    def __init__(
        self,
        width: int = 640,
        height: int = 480,
        camera_id: int = 0,
        fps: int = 30,
        name: str = "camera"
    ):
        """
        Initialize real camera sensor
        
        Args:
            width: Frame width in pixels
            height: Frame height in pixels
            camera_id: Camera device ID (0 for default)
            fps: Target frames per second
            name: Sensor name for identification
        """
        super().__init__(name=name)
        self.width = width
        self.height = height
        self.camera_id = camera_id
        self.fps = fps
        
        self._camera = CameraHardware(camera_id, width, height)
        self._initialized = False
        self._streaming_mode = False
        self._latest_frame = None
        self._frame_lock = threading.Lock()
        self._frame_count = 0
    
    async def initialize(self) -> bool:
        """
        Initialize the camera hardware
        
        Returns:
            True if initialization successful, False otherwise
        """
        try:
            # Test camera by opening and capturing a frame
            if not self._camera.open():
                return False
            
            success, frame = self._camera.read_frame()
            self._camera.close()  # Close after test
            
            if not success or frame is None:
                logger.error("Camera test capture failed")
                return False
            
            self._initialized = True
            self._enabled = True
            logger.info(f"Camera initialized successfully ({frame.shape[1]}x{frame.shape[0]})")
            return True
            
        except ImportError as e:
            logger.error(f"Failed to import OpenCV: {e}")
            logger.error("Install with: pip install opencv-python")
            return False
        except Exception as e:
            logger.error(f"Failed to initialize camera: {e}")
            return False
    
    async def read(self) -> Dict[str, Any]:
        """
        Read frame from camera
        In streaming mode: Returns cached frame
        In on-demand mode: Opens camera, captures, closes (power saving)
        
        Returns:
            Dictionary with frame data (base64 encoded) or error
        """
        import time
        import cv2
        
        if not self._initialized:
            return {
                "success": False,
                "timestamp": time.time(),
                "sensor": self.name,
                "error": "Camera not initialized"
            }
        
        if not self._enabled:
            return {
                "success": False,
                "timestamp": time.time(),
                "sensor": self.name,
                "error": "Camera disabled"
            }
        
        frame = None
        success = False
        
        try:
            if self._streaming_mode:
                # Streaming mode: Camera stays open, read from it
                if not self._camera.is_opened():
                    self._camera.open()
                
                success, frame = self._camera.read_frame()
                
                if success and frame is not None:
                    with self._frame_lock:
                        self._latest_frame = frame.copy()
                        self._frame_count += 1
            else:
                # On-demand mode: Open, capture, close (power saving)
                if not self._camera.open():
                    return {
                        "success": False,
                        "timestamp": time.time(),
                        "sensor": self.name,
                        "error": "Failed to open camera"
                    }
                
                success, frame = self._camera.read_frame()
                self._camera.close()  # Immediate close for power saving
            
            if not success or frame is None:
                return {
                    "success": False,
                    "timestamp": time.time(),
                    "sensor": self.name,
                    "width": 0,
                    "height": 0,
                    "error": "Frame capture failed"
                }
            
            # Encode frame as JPEG
            _, buffer = cv2.imencode('.jpg', frame)
            frame_base64 = base64.b64encode(buffer.tobytes()).decode('utf-8')
            
            return {
                "success": True,
                "timestamp": time.time(),
                "sensor": self.name,
                "width": frame.shape[1],
                "height": frame.shape[0],
                "frame_data": frame_base64,
                "frame_count": self._frame_count,
                "format": "jpeg",
                "encoding": "base64"
            }
            
        except Exception as e:
            logger.error(f"Error reading camera: {e}")
            return {
                "success": False,
                "timestamp": time.time(),
                "sensor": self.name,
                "error": str(e)
            }
    
    async def close(self) -> None:
        """Clean up camera resources"""
        try:
            self._streaming_mode = False
            self._enabled = False
            self._initialized = False
            self._camera.close()
            logger.info("Camera closed")
        except Exception as e:
            logger.error(f"Error closing camera: {e}")
    
    async def enable(self) -> bool:
        """Enable camera (doesn't open hardware yet)"""
        self._enabled = True
        return True
    
    async def disable(self) -> bool:
        """Disable camera and stop streaming if active"""
        await self.stop_streaming()
        self._enabled = False
        return True
    
    async def start_streaming(self) -> bool:
        """
        Start streaming mode (keeps camera open for continuous capture)
        
        Returns:
            True if streaming started successfully
        """
        if not self._enabled:
            logger.error("Cannot start streaming: Camera is disabled")
            return False
        
        if self._streaming_mode:
            return True  # Already streaming
        
        try:
            if self._camera.open():
                self._streaming_mode = True
                logger.info("Camera streaming started")
                return True
            else:
                logger.error("Failed to open camera for streaming")
                return False
        except Exception as e:
            logger.error(f"Error starting streaming: {e}")
            return False
    
    async def stop_streaming(self) -> bool:
        """
        Stop streaming mode (closes camera)
        
        Returns:
            True if streaming stopped successfully
        """
        if not self._streaming_mode:
            return True  # Already stopped
        
        try:
            self._streaming_mode = False
            self._camera.close()
            logger.info("Camera streaming stopped")
            return True
        except Exception as e:
            logger.error(f"Error stopping streaming: {e}")
            return False
    
    def is_streaming(self) -> bool:
        """Check if camera is in streaming mode"""
        return self._streaming_mode
    
    def get_info(self) -> Dict[str, Any]:
        """
        Get camera information and metadata
        
        Returns:
            Dictionary with camera details
        """
        return {
            "name": self.name,
            "type": "camera",
            "mode": "REAL",
            "enabled": self._enabled,
            "initialized": self._initialized,
            "streaming": self._streaming_mode,
            "width": self.width,
            "height": self.height,
            "fps": self.fps,
            "camera_id": self.camera_id,
            "frame_count": self._frame_count,
            "interface": "USB/CSI"
        }
    
    def is_available(self) -> bool:
        """
        Check if camera hardware is available
        
        Returns:
            True if camera is available, False otherwise
        """
        if not self._initialized:
            return False
        
        try:
            # Quick availability check
            if self._camera.is_opened():
                success, _ = self._camera.read_frame()
                return success
            else:
                # Try opening and reading
                if self._camera.open():
                    success, _ = self._camera.read_frame()
                    self._camera.close()
                    return success
                return False
        except Exception:
            return False

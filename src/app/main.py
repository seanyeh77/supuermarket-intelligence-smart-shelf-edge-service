"""
Main FastAPI application for Edge Service
"""

import os
import logging
import asyncio
import base64
import uvicorn
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from app.config import settings
from app.core import data_loop
from app.api import router
from app.sensors import create_camera

# Configure logging
logging.basicConfig(
    level=getattr(logging, settings.log_level),
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)


# Global camera instance for video feed
_camera = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan handler - startup and shutdown"""
    global _camera

    # Startup
    logger.info("Starting Edge Service...")
    logger.info(f"Sensor Mode: {settings.sensor_mode}")
    logger.info(f"Read Interval: {settings.sensor_read_interval}s")

    try:
        # Initialize data loop and sensors
        await data_loop.initialize()

        # Note: Camera is not initialized at startup to save power
        # It will be initialized on-demand when video streaming or capture is requested

        # Start the data collection loop
        await data_loop.start()

        logger.info("Edge Service started successfully")
    except Exception as e:
        logger.error(f"Failed to start Edge Service: {e}")
        raise

    yield

    # Shutdown
    logger.info("Shutting down Edge Service...")
    if _camera:
        await _camera.close()
    await data_loop.shutdown()
    logger.info("Edge Service shutdown complete")


# Create FastAPI application
app = FastAPI(
    title=settings.api_title,
    version=settings.api_version,
    description="Smart Shelf Edge Service - Thin Edge Client with Virtual Sensors",
    lifespan=lifespan,
    # Disable docs in production
    docs_url="/docs" if settings.api_docs_enabled else None,
    redoc_url="/redoc" if settings.api_docs_enabled else None,
    openapi_url="/openapi.json" if settings.api_docs_enabled else None,
)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Configure appropriately for production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include API routes
app.include_router(router, prefix="/api/v1")


@app.get("/")
async def root():
    """Root endpoint"""
    return {
        "service": settings.api_title,
        "version": settings.api_version,
        "sensor_mode": str(settings.sensor_mode),
        "status": "running",
    }


@app.get("/ping")
async def ping():
    """Simple ping endpoint"""
    return {"pong": True}


async def generate_video_frames():
    """
    Generate MJPEG video frames from VirtualCamera
    Yields frames in the format required for MJPEG streaming
    Camera is initialized on-demand when streaming starts
    Camera is closed when streaming ends to save power
    """
    global _camera

    # Initialize camera on-demand if not already initialized
    if not _camera:
        logger.info("Initializing camera for video streaming...")
        try:
            _camera = create_camera()
            await _camera.initialize()
            logger.info("Camera initialized successfully for video feed")
        except Exception as e:
            logger.error(f"Failed to initialize camera for video feed: {e}")
            return

    try:
        while True:
            # Read frame from camera
            frame_data = await _camera.read()

            if frame_data and frame_data.get("frame_data"):
                frame_bytes = base64.b64decode(frame_data["frame_data"])

                # Yield frame in MJPEG format
                yield (
                    b"--frame\r\n"
                    b"Content-Type: image/jpeg\r\n\r\n" + frame_bytes + b"\r\n"
                )

            # Control frame rate (approx 10 FPS for MJPEG stream)
            await asyncio.sleep(0.1)
    except asyncio.CancelledError:
        logger.info("Video feed cancelled")
    except Exception as e:
        logger.error(f"Error generating video frames: {e}")
    finally:
        # Close camera when streaming ends to save power
        if _camera:
            try:
                logger.info("Closing camera after video streaming ended")
                await _camera.close()
                _camera = None
                logger.info("Camera closed successfully")
            except Exception as e:
                logger.warning(f"Error closing camera: {e}")
                _camera = None


@app.get("/video_feed")
async def video_feed():
    """
    MJPEG video stream from VirtualCamera
    Returns multipart/x-mixed-replace stream for browser viewing
    """
    return StreamingResponse(
        generate_video_frames(), media_type="multipart/x-mixed-replace; boundary=frame"
    )


def dev():
    """Entry point for development (uv run dev)"""
    os.environ.setdefault("ENV_FILE", ".env.dev")
    # Ensure API documentation is enabled in development
    os.environ.setdefault("API_DOCS_ENABLED", "true")

    uvicorn.run("app.main:app", host="0.0.0.0", port=8000, reload=True)


def prod():
    """
    Entry point for production (uv run prod)
    Sets environment variables before importing settings to disable API docs
    """
    # Must set environment variables BEFORE any imports that use settings
    os.environ.setdefault("ENV_FILE", ".env")
    os.environ["API_DOCS_ENABLED"] = "false"
    
    # Import settings after environment is configured
    # This import is local to ensure environment variables are set first
    from app.config import get_settings
    prod_settings = get_settings()
    
    uvicorn.run(
        "app.main:app",
        host=prod_settings.api_host,
        port=prod_settings.api_port,
        reload=False
    )


if __name__ == "__main__":
    dev()

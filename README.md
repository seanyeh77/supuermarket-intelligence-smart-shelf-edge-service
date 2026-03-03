# Smart Shelf Edge Service

An edge computing service based on Thin Edge architecture for smart shelf sensor data collection and management.

## Project Overview

This service is a lightweight edge computing service specifically designed for smart shelves. It provides:

- **Sensor Management**: Real-time data collection from distance sensors and cameras
- **Dual Mode Operation**: Supports both real hardware (REAL) and virtual simulation (VIRTUAL) modes
- **High-Frequency Data Collection**: Continuous sensor reading at 3Hz (3 times per second)
- **Data Persistence**: Uses Redis to store sensor historical data
- **RESTful API**: Provides complete HTTP API for system control and data queries
- **Video Streaming**: Supports real-time camera video streaming

## 系統架構

```
┌─────────────────────────────────────────────────┐
│                  Nginx (Proxy)                  │
│                  Port: 80/443                   │
└─────────────────────────────────────────────────┘
                       ↓
┌─────────────────────────────────────────────────┐
│            FastAPI Edge Service                 │
│                 Port: 8000                      │
│  ┌──────────────────────────────────────────┐  │
│  │         SensorManager (3Hz Loop)         │  │
│  │  - Distance Sensor Reading               │  │
│  │  - Data Storage to Redis                 │  │
│  └──────────────────────────────────────────┘  │
│  ┌──────────────────────────────────────────┐  │
│  │          Camera Manager                  │  │
│  │  - Video Stream                          │  │
│  └──────────────────────────────────────────┘  │
└─────────────────────────────────────────────────┘
                       ↓
┌─────────────────────────────────────────────────┐
│               Redis Database                    │
│                 Port: 6379                      │
│  - Sensor History (List)                        │
│  - Latest Readings (String)                     │
│  - Configuration (Hash)                         │
└─────────────────────────────────────────────────┘
```

## Quick Start

### Prerequisites

- Python 3.10 or higher
- [uv](https://github.com/astral-sh/uv) - Fast Python package management tool
- Docker and Docker Compose (for containerized deployment)
- Redis (optional in development mode)

### Environment Setup

1. **Clone the project**

```bash
git clone <repository-url>
cd smart-shelf-edge-service
```

2. **Install uv (if not already installed)**

```bash
# macOS or Linux
curl -LsSf https://astral.sh/uv/install.sh | sh

# Or using pip
pip install uv
```

3. **Install project dependencies**

```bash
# uv will automatically install all dependencies (including dev dependencies)
uv sync

# Install real hardware dependencies on Jetson devices
uv sync --extra jetson
```

4. **Configure environment variables**

Create a `.env` file:

```bash
# Sensor mode (REAL or VIRTUAL)
SENSOR_MODE=VIRTUAL

# Redis configuration
REDIS_HOST=localhost
REDIS_PORT=6379

# Sensor read frequency (3Hz)
SENSOR_READ_INTERVAL=0.333

# Log level
LOG_LEVEL=INFO
```

### Local Execution

#### Method 1: Direct Execution (requires local Redis)

```bash
# Start Redis (in a separate terminal)
redis-server

# Run in development mode (enables API documentation)
uv run dev

# Run in production mode (disables API documentation for enhanced security)
uv run prod
```

#### Method 2: Using Docker Compose (Recommended)

```bash
# Start all services
docker-compose up -d

# View logs
docker-compose logs -f edge-service

# Stop services
docker-compose down
```

Services will start on the following ports:
- **API Service**: http://localhost:80
- **Redis**: localhost:6379

## API Documentation

### Development Environment

After starting the development service (`uv run dev`), visit the following URLs to view the complete API documentation:

- **Swagger UI**: http://localhost:8000/docs
- **ReDoc**: http://localhost:8000/redoc

### Production Environment

**Note**: For security reasons, API documentation is disabled by default in production mode (`uv run prod`). To enable documentation in production, set the environment variable:

```bash
export API_DOCS_ENABLED=true
uv run prod
```

### Main Endpoints

#### Health Check

```bash
# Basic health check
GET /api/v1/health

# System status
GET /api/v1/status
```

#### Sensor Management

```bash
# List all sensors
GET /api/v1/sensors

# Start sensor reading
POST /api/v1/sensors/start

# Stop sensor reading
POST /api/v1/sensors/stop
```

#### Data Query

```bash
# Get distance sensor historical data (timestamp in milliseconds)
# time_range_ms: time range in milliseconds, default 1000ms (1 second), range: 500-300000
GET /api/v1/sensors/distance/history?time_range_ms=1000

# Get latest reading
GET /api/v1/sensors/distance/latest
```

**Data Format:**
- All timestamps are in **milliseconds** (Unix timestamp in milliseconds)
- Historical data contains: `distance_mm` (distance in mm), `timestamp` (timestamp in ms), `sensor` (sensor name)
- `time_range_ms` parameter: Query time range from current time backwards (500ms - 300000ms)

#### Camera Related

```bash
# Capture a single photo (on-demand capture)
GET /api/v1/camera/capture

# Video stream (MJPEG) - camera starts automatically with the service
GET /video_feed
```

**Capture Endpoint Description**:
- Creates camera instance on-demand and captures a single photo
- Returns Base64 encoded image data
- Response contains: `image` (Base64 encoded), `width`, `height`, `timestamp`, `format`
- Automatically cleans up camera resources after use

#### Configuration Management

```bash
# Get current configuration
GET /api/v1/config

# Update configuration (requires JSON request body)
POST /api/v1/config
# Request body example:
# {
#   "sensor_enabled": true,
#   "read_interval": 0.333,
#   "max_history": 1000
# }

# Get sensor configuration from Redis
GET /api/v1/config/redis
```

#### Data Loop Control

```bash
# Control data collection loop (requires JSON request body)
POST /api/v1/loop/control
# Request body example: {"action": "start"} or {"action": "stop"}

# Get loop statistics
GET /api/v1/loop/stats
```

## Configuration

### Sensor Modes

The system supports two operating modes:

- **VIRTUAL** (Virtual Mode): For development and testing, uses simulated sensor data
- **REAL** (Real Mode): Connects to actual hardware sensors (requires Jetson platform)

Switch modes using the `SENSOR_MODE` environment variable:

```bash
export SENSOR_MODE=REAL  # Use real hardware
export SENSOR_MODE=VIRTUAL  # Use virtual sensors
```

### Redis Data Structure

The service uses the following keys in Redis:

```
edge:sensor:distance:latest     # Latest distance reading (String, JSON format)
edge:sensor:distance:history    # Historical reading list (List, each entry is JSON)
edge:sensor:distance:enabled    # Sensor enabled status (String)
edge:loop:running               # Loop running status (String)
```

**Data Format Example:**
```json
{
  "distance": 245,
  "timestamp": 1705392000000,
  "sensor_id": "distance_sensor_1"
}
```

> **Note**: All `timestamp` fields are Unix timestamps in milliseconds

## Testing

```bash
# Run all tests
uv run pytest

# Run tests and generate coverage report
uv run pytest --cov=src/app --cov-report=html

# View coverage report
open htmlcov/index.html
```

### Test Files Description

- `test_api.py` - API endpoint tests
- `test_sensor_manager.py` - Sensor manager tests
- `test_data_loop.py` - Data loop tests
- `test_integration.py` - Integration tests
- `test_virtual_*.py` - Virtual sensor tests
- `test_vl53l0x.py` - VL53L0X distance sensor tests

## Project Structure

```
smart-shelf-edge-service/
├── src/app/                   # Main application code
│   ├── main.py                # FastAPI application entry point
│   ├── config.py              # Configuration management
│   ├── api/                   # API routes and models
│   │   ├── routes.py          # REST API endpoints
│   │   └── models.py          # Pydantic data models
│   ├── core/                  # Core business logic
│   │   ├── sensor_manager.py  # Sensor manager (3Hz loop)
│   │   ├── data_loop.py       # Data collection control
│   │   └── redis_client.py    # Redis client
│   └── sensors/               # Sensor implementations
│       ├── base.py            # Sensor base class
│       ├── factory.py         # Sensor factory
│       ├── real_*.py          # Real hardware sensors
│       └── virtual_*.py       # Virtual simulated sensors
├── tests/                     # Test files
├── docs/                      # API documentation and examples
├── docker-compose.yml         # Docker Compose configuration
├── Dockerfile                 # Docker image definition
├── nginx.conf                 # Nginx reverse proxy configuration
├── pyproject.toml             # Python project configuration
└── uv.lock                    # uv dependencies
```

## Hardware Support

### Supported Sensors

- **Distance Sensor**: VL53L0X ToF (Time of Flight) distance sensor
  - I2C Bus: 1
  - I2C Address: 0x29
  - Measurement Range: 30-1000mm

- **Camera**: USB camera or CSI camera
  - Default Resolution: 640x480
  - Default Frame Rate: 30fps

### Jetson Platform Configuration

When running on NVIDIA Jetson devices:

1. Ensure Jetson.GPIO is installed
2. Install I2C tools:
   ```bash
   sudo apt-get install i2c-tools
   ```
3. Check I2C devices:
   ```bash
   sudo i2cdetect -y -r -a 1
   ```
4. Set environment variables:
   ```bash
   export SENSOR_MODE=REAL
   ```

## Troubleshooting

### Redis Connection Failed

```bash
# Check if Redis is running
redis-cli ping

# Check Docker container status
docker-compose ps
```

### Camera Failed to Start

```bash
# Check available camera devices
ls /dev/video*

# Test camera
ffplay /dev/video0
```

### Sensor Reading Failed

```bash
# Check I2C devices (Jetson)
sudo i2cdetect -y -r 1

# View application logs
docker-compose logs -f edge-service
```

## Development Guide

### Code Style

The project uses Ruff for code linting:

```bash
# Check code style
uv run ruff check

# Auto-fix
uv run ruff check --fix src/

# Format
uv run ruff format
```
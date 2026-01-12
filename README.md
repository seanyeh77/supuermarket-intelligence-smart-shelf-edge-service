# Edge Service - Smart Shelf System

A lightweight Python edge service for smart shelf monitoring, featuring real-time sensor data collection, video streaming, and RESTful API endpoints. Built with **Thin Edge Architecture** principles for scalable IoT deployments.

## Features

- 🔄 **3Hz Sensor Reading Loop** - Continuous distance sensor monitoring
- 📹 **Video Streaming** - Real-time MJPEG camera feed
- 🔌 **Dual Sensor Modes** - Virtual sensors for development, real hardware for production
- 🗄️ **Redis Integration** - Fast data storage and configuration management
- 🚀 **FastAPI** - High-performance async REST API
- 🐳 **Docker Ready** - Complete containerized deployment
- ✅ **100% Test Coverage** - 53 automated tests with pytest

## Supported Hardware

### Virtual Mode (Development)
- **Virtual Distance Sensor** - Simulated VL53L0X with configurable noise
- **Virtual Camera** - Generated test patterns and frames

### Real Mode (Production)
- **VL53L0X Distance Sensor** - Time-of-Flight I2C sensor (30mm - 1000mm range)
- **Camera** - USB webcam or Raspberry Pi Camera Module

See [docs/HARDWARE_SENSORS.md](docs/HARDWARE_SENSORS.md) for detailed hardware setup.

---

## Quick Start

### Prerequisites

- Python 3.10+
- Redis 7+ (optional if using Docker)
- [uv](https://github.com/astral-sh/uv) package manager (optional)

### Option 1: Using Docker (Recommended)

**1. Clone and configure**
```bash
git clone <repository-url>
cd edge-service

# Copy environment file
cp .env.example .env
```

**2. Start all services**
```bash
docker-compose up -d
```

This starts:
- **Redis** (port 6379) - Data storage
- **Edge Service** (port 8000) - API backend
- **Nginx** (port 80/443) - Reverse proxy

**3. Verify services**
```bash
# Check service status
docker-compose ps

# View logs
docker-compose logs -f edge-service

# Test API
curl http://localhost/api/ping
```

**4. Stop services**
```bash
docker-compose down

# Remove volumes (clears Redis data)
docker-compose down -v
```

### Option 2: Using uv (Local Development)

**1. Install dependencies**
```bash
# Install uv if not already installed
curl -LsSf https://astral.sh/uv/install.sh | sh

# Create virtual environment and install packages
uv venv
source .venv/bin/activate  # On Windows: .venv\Scripts\activate
uv pip install -e .
```

**2. Install development dependencies**
```bash
uv pip install pytest pytest-asyncio pytest-cov httpx
```

**3. Start Redis**
```bash
# Using Docker
docker run -d -p 6379:6379 --name redis redis:7-alpine

# Or install Redis locally (macOS)
brew install redis
brew services start redis

# Or install Redis (Ubuntu/Debian)
sudo apt-get install redis-server
sudo systemctl start redis
```

**4. Configure environment**
```bash
cp .env.example .env
# Edit .env to set REDIS_HOST=localhost
```

**5. Run the service**
```bash
# Development mode with auto-reload
uvicorn app.api.main:app --host 0.0.0.0 --port 8000 --reload

# Or using the app module
python -m uvicorn app.api.main:app --reload
```

**6. Run tests**
```bash
# Run all tests
pytest -v

# Run with coverage
pytest --cov=app --cov-report=term-missing

# Run specific test file
pytest tests/test_api.py -v
```

### Option 3: Using pip (Traditional)

```bash
# Create virtual environment
python3 -m venv .venv
source .venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Run service
uvicorn app.api.main:app --host 0.0.0.0 --port 8000 --reload
```

---

## Using the API

### Base URL

- **Docker**: `http://localhost/api`
- **Local**: `http://localhost:8000`

### Core Endpoints

#### Health & Status

**Ping**
```bash
curl http://localhost:8000/ping
```
Response:
```json
{
  "status": "ok",
  "message": "pong"
}
```

**Health Check**
```bash
curl http://localhost:8000/health
```
Response:
```json
{
  "status": "healthy",
  "service": "edge-service",
  "version": "2.0.0"
}
```

**System Status**
```bash
curl http://localhost:8000/status
```
Response:
```json
{
  "service": "edge-service",
  "version": "2.0.0",
  "sensor_mode": "VIRTUAL",
  "sensor_manager": {
    "running": true,
    "read_count": 1243,
    "error_count": 0,
    "frequency_hz": 3.0,
    "interval_s": 0.333
  }
}
```

### Sensor Control

**Start Distance Sensor**
```bash
curl -X POST http://localhost:8000/sensors/distance/start
```
Response:
```json
{
  "status": "success",
  "message": "Distance sensor started"
}
```

**Stop Distance Sensor**
```bash
curl -X POST http://localhost:8000/sensors/distance/stop
```
Response:
```json
{
  "status": "success",
  "message": "Distance sensor stopped"
}
```

### Sensor Data

**Get Latest Reading**
```bash
curl http://localhost:8000/sensors/distance/latest
```
Response:
```json
{
  "timestamp": "2026-01-12T10:30:45.123Z",
  "distance_mm": 342.5,
  "sensor": "distance",
  "unit": "mm"
}
```

**Get Reading History**
```bash
curl http://localhost:8000/sensors/distance/history?limit=10
```
Response:
```json
{
  "sensor": "distance",
  "count": 10,
  "readings": [
    {
      "timestamp": "2026-01-12T10:30:45.123Z",
      "distance_mm": 342.5
    },
    {
      "timestamp": "2026-01-12T10:30:44.790Z",
      "distance_mm": 338.2
    }
  ]
}
```

### Configuration

**Get Current Config**
```bash
curl http://localhost:8000/config
```
Response:
```json
{
  "sensor_mode": "VIRTUAL",
  "read_interval": 0.333,
  "enabled": true,
  "log_level": "INFO"
}
```

**Update Config**
```bash
curl -X PUT http://localhost:8000/config \
  -H "Content-Type: application/json" \
  -d '{
    "enabled": false,
    "read_interval": 1.0
  }'
```
Response:
```json
{
  "status": "success",
  "message": "Configuration updated",
  "config": {
    "enabled": false,
    "read_interval": 1.0
  }
}
```

### Video Streaming

**MJPEG Video Feed**
```bash
# Access in browser or video player
open http://localhost:8000/video_feed

# Or stream with curl
curl http://localhost:8000/video_feed

# Or use in HTML
# <img src="http://localhost:8000/video_feed" />
```

**Start Camera Streaming**
```bash
curl -X POST http://localhost:8000/camera/start
```

**Stop Camera Streaming**
```bash
curl -X POST http://localhost:8000/camera/stop
```

### API Documentation

Interactive API documentation is available at:

- **Swagger UI**: `http://localhost:8000/docs`
- **ReDoc**: `http://localhost:8000/redoc`

---

## Configuration

### Environment Variables

Key settings in `.env`:

| Variable | Default | Description |
|----------|---------|-------------|
| `SENSOR_MODE` | `VIRTUAL` | `VIRTUAL` for development, `REAL` for hardware |
| `SENSOR_READ_INTERVAL` | `0.333` | Sensor read frequency (seconds) - 0.333 = 3Hz |
| `REDIS_HOST` | `localhost` | Redis server hostname |
| `REDIS_PORT` | `6379` | Redis server port |
| `API_HOST` | `0.0.0.0` | API server bind address |
| `API_PORT` | `8000` | API server port |
| `LOG_LEVEL` | `INFO` | Logging level (DEBUG, INFO, WARNING, ERROR) |

### Redis Keys

The service uses the following Redis keys:

- `sensor:config` - Sensor configuration (enabled, read_interval)
- `sensor:distance:history` - Time-series distance readings (list, max 1000)
- `sensor:distance:latest` - Most recent distance reading

---

## Development

### Project Structure

```
edge-service/
├── app/
│   ├── api/          # FastAPI endpoints
│   │   ├── main.py   # API application
│   │   └── routes/   # API route handlers
│   ├── core/         # Core business logic
│   │   ├── data_loop.py      # Main 3Hz sensor loop
│   │   └── sensor_manager.py # Sensor lifecycle management
│   ├── grpc/         # gRPC server (optional)
│   └── sensors/      # Sensor implementations
│       ├── base.py            # Abstract sensor interface
│       ├── virtual_distance.py # Virtual distance sensor
│       ├── virtual_camera.py   # Virtual camera
│       ├── real_distance.py    # VL53L0X hardware
│       ├── real_camera.py      # Camera hardware
│       └── factory.py          # Sensor factory
├── tests/            # Unit and integration tests
├── docs/             # API documentation (OpenAPI specs)
├── config.py         # Configuration management
└── pyproject.toml    # Project dependencies
```

### Running Tests

```bash
# All tests
pytest -v

# With coverage report
pytest --cov=app --cov-report=html
open htmlcov/index.html

# Specific test categories
pytest tests/test_api.py -v           # API tests
pytest tests/test_core_loop.py -v     # Core loop tests
pytest tests/test_virtual_*.py -v     # Virtual sensor tests

# Watch mode (requires pytest-watch)
ptw -- -v
```

### Code Quality

```bash
# Install linting tools
uv pip install ruff mypy

# Run linter
ruff check app/ tests/

# Run type checker
mypy app/

# Format code
ruff format app/ tests/
```

### Hardware Development

For deploying to Raspberry Pi with real sensors:

1. **Install hardware dependencies**
   ```bash
   uv pip install -e ".[hardware]"
   ```

2. **Set environment**
   ```bash
   # In .env
   SENSOR_MODE=REAL
   ```

3. **Configure hardware** (see [docs/HARDWARE_SENSORS.md](docs/HARDWARE_SENSORS.md))
   - Enable I2C for VL53L0X
   - Enable camera interface
   - Set proper permissions

---

## Architecture

### Thin Edge Design

The service follows **Thin Edge** principles:

- **Stateless API** - Configuration stored in Redis, not memory
- **Background Processing** - Sensor loop runs independently from API
- **Non-blocking** - API endpoints return immediately, data from cache
- **Horizontal Scaling** - Multiple instances can read from shared Redis

### Data Flow

```
┌─────────────────┐
│  SensorManager  │ ─── 3Hz Loop ───┐
│  (Background)   │                 │
└─────────────────┘                 ▼
                              ┌──────────┐
                              │  Redis   │
                              │  Cache   │
                              └──────────┘
                                    ▲
┌─────────────────┐                 │
│   FastAPI       │ ─── Read ───────┘
│   (REST API)    │
└─────────────────┘
        │
        ▼
   HTTP Clients
```

### Async Architecture

- **FastAPI** - Async request handling
- **SensorManager** - Background asyncio task
- **Redis** - Async client (redis.asyncio)
- **Sensors** - Async read/write operations

---

## Deployment

### Production with Docker

```bash
# Build and deploy
docker-compose -f docker-compose.yml up -d

# View logs
docker-compose logs -f

# Scale edge service (if needed)
docker-compose up -d --scale edge-service=3

# Update service
docker-compose pull
docker-compose up -d
```

### Systemd Service (Linux)

Create `/etc/systemd/system/edge-service.service`:

```ini
[Unit]
Description=Edge Service
After=network.target redis.service

[Service]
Type=simple
User=pi
WorkingDirectory=/opt/edge-service
Environment="PATH=/opt/edge-service/.venv/bin"
ExecStart=/opt/edge-service/.venv/bin/uvicorn app.api.main:app --host 0.0.0.0 --port 8000
Restart=always

[Install]
WantedBy=multi-user.target
```

Enable and start:
```bash
sudo systemctl enable edge-service
sudo systemctl start edge-service
sudo systemctl status edge-service
```

---

## Troubleshooting

### Service Won't Start

**Check Redis connection**
```bash
redis-cli ping  # Should return PONG
```

**Check logs**
```bash
# Docker
docker-compose logs edge-service

# Local
tail -f edge-service.log
```

### Sensor Not Reading

**Check sensor mode**
```bash
curl http://localhost:8000/config
# Verify sensor_mode matches your setup
```

**Check if sensor is enabled**
```bash
curl http://localhost:8000/status
# Verify sensor_manager.running = true
```

**Restart sensor loop**
```bash
curl -X POST http://localhost:8000/sensors/distance/stop
curl -X POST http://localhost:8000/sensors/distance/start
```

### Hardware Issues

See [docs/HARDWARE_SENSORS.md](docs/HARDWARE_SENSORS.md) for:
- I2C troubleshooting
- Camera permissions
- Hardware detection

---

## Contributing

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Write tests for new functionality
4. Ensure all tests pass (`pytest -v`)
5. Commit changes (`git commit -m 'Add amazing feature'`)
6. Push to branch (`git push origin feature/amazing-feature`)
7. Open a Pull Request

---

## License

MIT License - see LICENSE file for details

---

## Support

- **Documentation**: [docs/](docs/)
- **Issues**: GitHub Issues
- **API Examples**: [example/](example/)

---

## Changelog

### v2.0.0 (2026-01-12)
- ✨ Added real hardware sensor support (VL53L0X, Camera)
- ✨ Implemented factory pattern for sensor creation
- ✨ Added comprehensive hardware documentation
- 🔧 Refactored to Thin Edge architecture
- ✅ Achieved 100% test coverage (53 tests)
- 🐳 Docker Compose deployment ready
- 📝 Complete API documentation

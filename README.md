# Smart Shelf Edge Service

智能貨架邊緣服務 - 一個基於 Thin Edge 架構的邊緣計算服務，用於智能貨架的傳感器數據採集與管理。

## 項目簡介

本服務是一個輕量級的邊緣計算服務，專為智能貨架設計。它提供：

- **傳感器管理**：支持距離感測器和攝像頭的即時數據採集
- **雙模式運行**：支持真實硬件（REAL）和虛擬模擬（VIRTUAL）兩種模式
- **高頻數據採集**：3Hz（每秒3次）的連續傳感器讀取
- **數據持久化**：使用 Redis 存儲傳感器歷史數據
- **RESTful API**：提供完整的 HTTP API 用於系統控制和數據查詢
- **視頻串流**：支持即時攝像頭視頻流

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

##  快速開始

### 前置要求

- Python 3.10 或更高版本
- [uv](https://github.com/astral-sh/uv) - 快速的 Python 套件管理工具
- Docker 和 Docker Compose（用於容器化部署）
- Redis（開發模式下可選）

### 環境設定

1. **克隆項目**

```bash
git clone <repository-url>
cd smart-shelf-edge-service
```

2. **安裝 uv（如果尚未安裝）**

```bash
# macOS 或 Linux
curl -LsSf https://astral.sh/uv/install.sh | sh

# 或使用 pip
pip install uv
```

3. **安裝項目依賴**

```bash
# uv 會自動安裝所有依賴（包括開發依賴）
uv sync

# 在 Jetson 設備上安裝真實硬件依賴
uv sync --extra jetson
```

4. **配置環境變量**

創建 `.env` 文件：

```bash
# 傳感器模式 (REAL 或 VIRTUAL)
SENSOR_MODE=VIRTUAL

# Redis 配置
REDIS_HOST=localhost
REDIS_PORT=6379

# 傳感器讀取頻率 (3Hz)
SENSOR_READ_INTERVAL=0.333

# 日誌級別
LOG_LEVEL=INFO
```

### 本地運行

#### 方式一：直接運行（需要本地 Redis）

```bash
# 啟動 Redis（需要另開終端）
redis-server

# 開發模式運行（啟用 API 文檔）
uv run dev

# 生產模式運行（禁用 API 文檔以增強安全性）
uv run prod
```

#### 方式二：使用 Docker Compose（推薦）

```bash
# 啟動所有服務
docker-compose up -d

# 查看日誌
docker-compose logs -f edge-service

# 停止服務
docker-compose down
```

服務將在以下端口啟動：
- **API 服務**: http://localhost:80
- **Redis**: localhost:6379

##  API 文檔

### 開發環境

啟動開發服務後（`uv run dev`），訪問以下地址查看完整的 API 文檔：

- **Swagger UI**: http://localhost:8000/docs
- **ReDoc**: http://localhost:8000/redoc

### 生產環境

**注意**：為了安全，生產環境（`uv run prod`）默認禁用 API 文檔。如需在生產環境啟用文檔，請設置環境變量：

```bash
export API_DOCS_ENABLED=true
uv run prod
```

### 主要端點

#### 健康檢查

```bash
# 基本健康檢查
GET /api/v1/health

# 系統狀態
GET /api/v1/status
```

#### 傳感器管理

```bash
# 列出所有傳感器
GET /api/v1/sensors

# 啟動傳感器讀取
POST /api/v1/sensors/start

# 停止傳感器讀取
POST /api/v1/sensors/stop
```

#### 數據查詢

```bash
# 獲取距離感測器歷史數據（時間戳為毫秒單位）
# time_range_ms: 時間範圍（毫秒），默認 1000ms（1秒），範圍：500-300000
GET /api/v1/sensors/distance/history?time_range_ms=1000

# 獲取最新讀數
GET /api/v1/sensors/distance/latest
```

**數據格式說明：**
- 所有時間戳均以**毫秒**為單位（Unix timestamp in milliseconds）
- 歷史數據包含：`distance_mm`（距離，單位：mm）、`timestamp`（毫秒時間戳）、`sensor`（傳感器名稱）
- `time_range_ms` 參數：查詢從當前時間往前推的時間範圍（500ms - 300000ms）

#### 攝像頭相關

```bash
# 拍攝單張照片（按需捕獲）
GET /api/v1/camera/capture

# 視頻流（MJPEG）- 攝像頭隨服務啟動自動運行
GET /video_feed
```

**拍照端點說明**：
- 按需創建攝像頭實例並拍攝單張照片
- 返回 Base64 編碼的圖像數據
- 響應包含：`image`（Base64 編碼）、`width`、`height`、`timestamp`、`format`
- 使用後自動清理攝像頭資源

#### 配置管理

```bash
# 獲取當前配置
GET /api/v1/config

# 更新配置（需要 JSON 請求體）
POST /api/v1/config
# 請求體範例：
# {
#   "sensor_enabled": true,
#   "read_interval": 0.333,
#   "max_history": 1000
# }

# 獲取 Redis 中的傳感器配置
GET /api/v1/config/redis
```

#### 數據循環控制

```bash
# 控制數據採集循環（需要 JSON 請求體）
POST /api/v1/loop/control
# 請求體範例：{"action": "start"} 或 {"action": "stop"}

# 獲取循環統計信息
GET /api/v1/loop/stats
```

## 🔧 配置說明

### 傳感器模式

系統支持兩種運行模式：

- **VIRTUAL**（虛擬模式）：用於開發和測試，使用模擬的傳感器數據
- **REAL**（真實模式）：連接實際硬件傳感器（需要 Jetson 平台）

通過環境變量 `SENSOR_MODE` 切換：

```bash
export SENSOR_MODE=REAL  # 使用真實硬件
export SENSOR_MODE=VIRTUAL  # 使用虛擬傳感器
```

### Redis 數據結構

服務在 Redis 中使用以下鍵：

```
edge:sensor:distance:latest     # 最新距離讀數（String，JSON 格式）
edge:sensor:distance:history    # 歷史讀數列表（List，每條為 JSON）
edge:sensor:distance:enabled    # 傳感器啟用狀態（String）
edge:loop:running               # 循環運行狀態（String）
```

**數據格式範例：**
```json
{
  "distance": 245,
  "timestamp": 1705392000000,
  "sensor_id": "distance_sensor_1"
}
```

> **注意**：所有 `timestamp` 欄位均為毫秒單位的 Unix 時間戳

## 測試

```bash
# 運行所有測試
uv run pytest

# 運行測試並生成覆蓋率報告
uv run pytest --cov=src/app --cov-report=html

# 查看覆蓋率報告
open htmlcov/index.html
```

### 測試文件說明

- `test_api.py` - API 端點測試
- `test_sensor_manager.py` - 傳感器管理器測試
- `test_data_loop.py` - 數據循環測試
- `test_integration.py` - 整合測試
- `test_virtual_*.py` - 虛擬傳感器測試
- `test_vl53l0x.py` - VL53L0X 距離感測器測試

## 項目結構

```
smart-shelf-edge-service/
├── src/app/                   # 主應用程序代碼
│   ├── main.py                # FastAPI 應用入口
│   ├── config.py              # 配置管理
│   ├── api/                   # API 路由和模型
│   │   ├── routes.py          # REST API 端點
│   │   └── models.py          # Pydantic 數據模型
│   ├── core/                  # 核心業務邏輯
│   │   ├── sensor_manager.py  # 傳感器管理器（3Hz 循環）
│   │   ├── data_loop.py       # 數據採集控制
│   │   └── redis_client.py    # Redis 客戶端
│   └── sensors/               # 傳感器實現
│       ├── base.py            # 傳感器基類
│       ├── factory.py         # 傳感器工廠
│       ├── real_*.py          # 真實硬件傳感器
│       └── virtual_*.py       # 虛擬模擬傳感器
├── tests/                     # 測試文件
├── docs/                      # API 文檔和示例
├── docker-compose.yml         # Docker Compose 配置
├── Dockerfile                 # Docker 鏡像定義
├── nginx.conf                 # Nginx 反向代理配置
├── pyproject.toml             # Python 項目配置
└── uv.lock                    # uv 依賴
```

##  硬件支持

### 支持的傳感器

- **距離感測器**: VL53L0X ToF（Time of Flight）距離感測器
  - I2C 總線: 1
  - I2C 地址: 0x29
  - 測量範圍: 30-1000mm

- **攝像頭**: USB 攝像頭或 CSI 攝像頭
  - 默認分辨率: 640x480
  - 默認幀率: 30fps

### Jetson 平台配置

在 NVIDIA Jetson 設備上運行時：

1. 確保已安裝 Jetson.GPIO
2. 安裝 I2C 工具：
   ```bash
   sudo apt-get install i2c-tools
   ```
3. 檢查 I2C 設備：
   ```bash
   sudo i2cdetect -y -r -a 1
   ```
4. 設置環境變量：
   ```bash
   export SENSOR_MODE=REAL
   ```

## 故障排除

### Redis 連接失敗

```bash
# 檢查 Redis 是否運行
redis-cli ping

# 檢查 Docker 容器狀態
docker-compose ps
```

### 攝像頭無法啟動

```bash
# 檢查可用的攝像頭設備
ls /dev/video*

# 測試攝像頭
ffplay /dev/video0
```

### 傳感器讀取失敗

```bash
# 檢查 I2C 設備（Jetson）
sudo i2cdetect -y -r 1

# 查看應用日誌
docker-compose logs -f edge-service
```

## 開發指南

### 代碼風格

項目使用 Ruff 進行代碼檢查：

```bash
# 檢查代碼風格
uv run ruff check

# 自動修復
uv run ruff check --fix src/

# 格式化
uv run ruff foramt
```
import time
import board
import busio
import adafruit_vl53l0x

# 初始化 I2C
i2c = busio.I2C(board.SCL, board.SDA)

try:
    print("正在初始化 VL53L0X...")
    vl53 = adafruit_vl53l0x.VL53L0X(i2c)
    
    print("感測器就緒！(按 Ctrl+C 停止)")
    print("-" * 20)

    while True:
        # 讀取距離
        print("距離: {} mm".format(vl53.range))
        time.sleep(1.0)

except ValueError as e:
    print(f"錯誤: {e}")
except Exception as e:
    print(f"發生未預期的錯誤: {e}")

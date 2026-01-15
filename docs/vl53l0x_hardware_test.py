import time
import board
import busio
import adafruit_vl53l0x

i2c = busio.I2C(board.SCL, board.SDA)

try:
    vl53 = adafruit_vl53l0x.VL53L0X(i2c)
    while True:
        print("distance: {} mm".format(vl53.range))
        time.sleep(1.0)

except ValueError as e:
    print(f"Value Error: {e}")
except Exception as e:
    print(f"Error: {e}")

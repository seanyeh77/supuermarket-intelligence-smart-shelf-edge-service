from Senser.VL53L0XSensor import VL53L0XSensor

def main():
    senser = VL53L0XSensor(measurement_timing_budget=300000)
    if senser.is_available():
        last_status = None
        while True:
            data = senser.read()
            distance = data['distance_mm']

            if distance > 4000:
                status = "out_of_range"
                message = "Object is out of range (>4000 mm)"
            elif distance < 2000:
                status = "too_close"
                message = "Object is too close (<2000 mm)"
            else:
                status = "normal"
                message = "Object is within range (2000-4000 mm)"

            if status != last_status:
                print(f"Distance: {distance} mm - {message}")
                last_status = status
    else:
        print("VL53L0X sensor not available.")


if __name__ == "__main__":
    main()

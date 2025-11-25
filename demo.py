import cv2
import requests
import csv
import os
from datetime import datetime
from Senser.VL53L0XSensor import VL53L0XSensor
from Senser.Camera import CameraSensor

def save_to_csv(data, csv_filename="analysis_results.csv"):
    """Save analysis results to CSV file."""
    file_exists = os.path.isfile(csv_filename)
    
    # Flatten the data structure for CSV
    row = {
        'timestamp': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
        'sensor_distance_mm': data.get('distance_mm', ''),
        'status': data.get('status', ''),
        'success': data.get('success', False),
    }
    
    # Add analysis results if available
    if 'analysis' in data:
        analysis = data['analysis']
        # Add all fields from API response
        row['body_detected'] = analysis.get('body_detected', '')
        row['face_detected'] = analysis.get('face_detected', '')
        row['api_distance_mm'] = analysis.get('distance_mm', '')
        row['gaze_x'] = analysis.get('gaze_x', '')
        row['gaze_y'] = analysis.get('gaze_y', '')
    
    # Write to CSV
    with open(csv_filename, 'a', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=row.keys())
        if not file_exists:
            writer.writeheader()
        writer.writerow(row)
    
    print(f"Results saved to {csv_filename}")

def analyze_image(image_data, api_url="http://localhost:8081/analyze"):
    """Send image to API for analysis."""
    try:
        # Encode image to JPEG format in memory
        _, img_encoded = cv2.imencode('.jpg', image_data)
        files = {'image': ('image.jpg', img_encoded.tobytes(), 'image/jpeg')}
        params = {
            'detect_body': 'true',
            'include_gaze': 'true',
            'include_distance': 'true',
            'detect_face': 'true'
        }
        response = requests.post(api_url, files=files, params=params, timeout=10)
        
        if response.status_code == 200:
            return response.json()
        else:
            print(f"API Error: {response.status_code} - {response.text}")
            return None
    except Exception as e:
        print(f"Error calling API: {e}")
        return None

def main():
    distance_sensor = VL53L0XSensor()
    camera = CameraSensor()
    
    if not distance_sensor.is_available():
        print("VL53L0X sensor not available.")
        return
    
    if not camera.is_available():
        print("Camera not available.")
        return
    
    print("Sensors initialized. Monitoring distance...")
    camera.enable()
    
    last_status = None
    capture_cooldown = 0  # Prevent rapid captures
    
    try:
        while True:
            data = distance_sensor.read()
            distance = data['distance_mm']

            if distance > 4000:
                status = "out_of_range"
                message = "Object is out of range (>4000 mm)"
            elif distance < 2000:
                status = "too_close"
                message = f"Object is too close ({distance} mm)"
                
                # Trigger photo capture and analysis
                if status != last_status and capture_cooldown == 0:
                    print(f"\n=== TRIGGERED: Distance {distance} mm ===")
                    
                    # Capture image
                    frame_data = camera.read()
                    if frame_data['success']:
                        print("Image captured")
                        
                        # Send to API for analysis (without saving to disk)
                        print("Analyzing image...")
                        analysis_result = analyze_image(frame_data['frame'])
                        
                        if analysis_result:
                            print(f"Analysis completed: {analysis_result}")
                            
                            # Save to CSV
                            csv_data = {
                                'distance_mm': distance,
                                'status': status,
                                'success': True,
                                'analysis': analysis_result
                            }
                            save_to_csv(csv_data)
                        else:
                            print("Analysis failed")
                            csv_data = {
                                'distance_mm': distance,
                                'status': status,
                                'success': False
                            }
                            save_to_csv(csv_data)
                        
                        capture_cooldown = 30  # Wait 30 cycles before next capture
                    else:
                        print("Failed to capture image")
            else:
                status = "normal"
                message = "Object is within range (2000-4000 mm)"

            if status != last_status:
                print(f"Distance: {distance} mm - {message}")
                last_status = status
            
            # Decrease cooldown
            if capture_cooldown > 0:
                capture_cooldown -= 1
                
    except KeyboardInterrupt:
        print("\nStopping...")
    finally:
        camera.disable()


if __name__ == "__main__":
    main()

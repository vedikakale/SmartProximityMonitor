import time
import board
import busio
from PIL import Image, ImageDraw, ImageFont
import adafruit_ssd1306
import RPi.GPIO as GPIO

# --- Physical Pin -> BCM GPIO Mapping ---
# TRIG  = Physical Pin 16 -> BCM 23
# ECHO  = Physical Pin 18 -> BCM 24 (via voltage divider)
# GREEN = Physical Pin 11 -> BCM 17 (Far)
# YELLOW= Physical Pin 13 -> BCM 27 (Medium)
# RED   = Physical Pin 15 -> BCM 22 (Close)
TRIG_PIN = 23
ECHO_PIN = 24
GREEN_LED = 17
YELLOW_LED = 27
RED_LED = 22

# Distance thresholds in centimeters
CLOSE_THRESHOLD_CM = 15.0   # <= 15 cm: Red LED
MEDIUM_THRESHOLD_CM = 40.0  # 15-40 cm: Yellow LED, > 40 cm: Green LED

# OLED resolution (change to 128, 32 if using a 128x32 display)
OLED_WIDTH = 128
OLED_HEIGHT = 64
OLED_ADDRESS = 0x3C

GPIO.setmode(GPIO.BCM)
GPIO.setwarnings(False)

GPIO.setup(TRIG_PIN, GPIO.OUT)
GPIO.setup(ECHO_PIN, GPIO.IN)
GPIO.setup(GREEN_LED, GPIO.OUT)
GPIO.setup(YELLOW_LED, GPIO.OUT)
GPIO.setup(RED_LED, GPIO.OUT)

GPIO.output(TRIG_PIN, GPIO.LOW)
GPIO.output(GREEN_LED, GPIO.LOW)
GPIO.output(YELLOW_LED, GPIO.LOW)
GPIO.output(RED_LED, GPIO.LOW)

i2c = busio.I2C(board.SCL, board.SDA)
oled = adafruit_ssd1306.SSD1306_I2C(OLED_WIDTH, OLED_HEIGHT, i2c, addr=OLED_ADDRESS)
oled.fill(0)
oled.show()

image = Image.new("1", (OLED_WIDTH, OLED_HEIGHT))
draw = ImageDraw.Draw(image)
font = ImageFont.load_default()


def measure_distance_cm(timeout_s=0.04):
    """Trigger HC-SR04 and return distance in cm, or None on timeout."""
    GPIO.output(TRIG_PIN, GPIO.HIGH)
    time.sleep(0.00001)  # 10 microsecond pulse
    GPIO.output(TRIG_PIN, GPIO.LOW)

    pulse_start = time.monotonic()
    deadline = pulse_start + timeout_s
    while GPIO.input(ECHO_PIN) == GPIO.LOW:
        pulse_start = time.monotonic()
        if pulse_start > deadline:
            return None

    pulse_end = pulse_start
    deadline = pulse_start + timeout_s
    while GPIO.input(ECHO_PIN) == GPIO.HIGH:
        pulse_end = time.monotonic()
        if pulse_end > deadline:
            return None

    elapsed_s = pulse_end - pulse_start
    # Speed of sound ~34300 cm/s; divide by 2 for round trip
    distance_cm = (elapsed_s * 34300.0) / 2.0
    if distance_cm < 2.0 or distance_cm > 400.0:
        return None
    return round(distance_cm, 1)


def set_leds(zone):
    """Light only the LED matching 'CLOSE', 'MEDIUM', 'FAR', or 'NONE'."""
    GPIO.output(RED_LED, GPIO.HIGH if zone == "CLOSE" else GPIO.LOW)
    GPIO.output(YELLOW_LED, GPIO.HIGH if zone == "MEDIUM" else GPIO.LOW)
    GPIO.output(GREEN_LED, GPIO.HIGH if zone == "FAR" else GPIO.LOW)


def update_oled(distance_cm, zone):
    """Draw current distance and zone status onto the OLED buffer."""
    draw.rectangle((0, 0, OLED_WIDTH, OLED_HEIGHT), outline=0, fill=0)
    draw.text((4, 4), "Proximity Monitor", font=font, fill=255)

    if distance_cm is None:
        draw.text((4, 24), "Distance: --- cm", font=font, fill=255)
        draw.text((4, 42), "Status: Out of range", font=font, fill=255)
    else:
        draw.text((4, 24), f"Distance: {distance_cm:.1f} cm", font=font, fill=255)
        draw.text((4, 42), f"Zone: {zone}", font=font, fill=255)

    oled.image(image)
    oled.show()


try:
    while True:
        dist = measure_distance_cm()

        if dist is None:
            zone = "NONE"
            set_leds("NONE")
            print("Out of range / no echo")
        elif dist <= CLOSE_THRESHOLD_CM:
            zone = "CLOSE"
            set_leds("CLOSE")
            print(f"Distance: {dist:.1f} cm | Zone: CLOSE")
        elif dist <= MEDIUM_THRESHOLD_CM:
            zone = "MEDIUM"
            set_leds("MEDIUM")
            print(f"Distance: {dist:.1f} cm | Zone: MEDIUM")
        else:
            zone = "FAR"
            set_leds("FAR")
            print(f"Distance: {dist:.1f} cm | Zone: FAR")

        update_oled(dist, zone)
        time.sleep(0.15)

except KeyboardInterrupt:
    print("\nStopping monitor...")
finally:
    set_leds("NONE")
    oled.fill(0)
    oled.show()
    GPIO.cleanup()

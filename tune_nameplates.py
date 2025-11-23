import cv2
import numpy as np

IMG_PATH = "calibration.png"  # your captured table

img = cv2.imread(IMG_PATH)
if img is None:
    raise SystemExit(f"Could not load {IMG_PATH}")

h, w = img.shape[:2]
print("Image size:", w, "x", h)

# Make a working copy
orig = img.copy()

# Window for tuning
cv2.namedWindow("mask", cv2.WINDOW_NORMAL)
cv2.namedWindow("contours", cv2.WINDOW_NORMAL)

# --- Trackbars ---

def nothing(x):
    pass

# HSV ranges
cv2.createTrackbar("H_min", "mask", 0, 179, nothing)
cv2.createTrackbar("H_max", "mask", 179, 179, nothing)
cv2.createTrackbar("S_min", "mask", 0, 255, nothing)
cv2.createTrackbar("S_max", "mask", 60, 255, nothing)
cv2.createTrackbar("V_min", "mask", 40, 255, nothing)
cv2.createTrackbar("V_max", "mask", 120, 255, nothing)

# Contour filters
cv2.createTrackbar("area_min",  "contours", 1500, 50000, nothing)
cv2.createTrackbar("area_max",  "contours", 30000, 50000, nothing)
cv2.createTrackbar("asp_min_x10", "contours", 20, 100, nothing)  # aspect*10
cv2.createTrackbar("asp_max_x10", "contours", 60, 100, nothing)

while True:
    # Read trackbar values
    H_min = cv2.getTrackbarPos("H_min", "mask")
    H_max = cv2.getTrackbarPos("H_max", "mask")
    S_min = cv2.getTrackbarPos("S_min", "mask")
    S_max = cv2.getTrackbarPos("S_max", "mask")
    V_min = cv2.getTrackbarPos("V_min", "mask")
    V_max = cv2.getTrackbarPos("V_max", "mask")

    area_min = cv2.getTrackbarPos("area_min", "contours")
    area_max = cv2.getTrackbarPos("area_max", "contours")
    asp_min = cv2.getTrackbarPos("asp_min_x10", "contours") / 10.0
    asp_max = cv2.getTrackbarPos("asp_max_x10", "contours") / 10.0

    hsv = cv2.cvtColor(orig, cv2.COLOR_BGR2HSV)
    lower = np.array([H_min, S_min, V_min], dtype=np.uint8)
    upper = np.array([H_max, S_max, V_max], dtype=np.uint8)
    mask = cv2.inRange(hsv, lower, upper)

    # Morphology to clean up
    kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (7,7))
    mask_clean = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel, iterations=2)

    # Show mask
    cv2.imshow("mask", mask_clean)

    # Find contours on mask
    contours, _ = cv2.findContours(mask_clean, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

    debug = orig.copy()
    for cnt in contours:
        x, y, bw, bh = cv2.boundingRect(cnt)
        area = bw * bh
        if area < area_min or area > area_max:
            continue
        aspect = bw / float(bh)
        if aspect < asp_min or aspect > asp_max:
            continue

        # Draw rect
        cv2.rectangle(debug, (x, y), (x + bw, y + bh), (0, 255, 0), 2)

    cv2.imshow("contours", debug)

    key = cv2.waitKey(30) & 0xFF
    if key == 27:  # ESC to quit
        break

cv2.destroyAllWindows()

print("When it looked good, note these values:")
print("H_min, H_max, S_min, S_max, V_min, V_max, area_min, area_max, asp_min, asp_max")

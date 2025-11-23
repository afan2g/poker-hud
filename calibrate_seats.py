import cv2

IMG_PATH = "calibration.png"   # your client capture
N_SEATS = 8                    # how many nameplates to mark

img = cv2.imread(IMG_PATH)
if img is None:
    raise SystemExit(f"Could not load {IMG_PATH}")

h, w = img.shape[:2]
print(f"Image size: {w} x {h}")
print("Instructions:")
print("  - Left-click top-left and bottom-right corners of EACH name box.")
print(f"  - You need {N_SEATS} rectangles (so {2*N_SEATS} clicks).")
print("  - After each pair, normalized coords & sizes will be printed.\n")

img_draw = img.copy()
clicks = []
rects = []

def on_mouse(event, x, y, flags, param):
    global img_draw, clicks, rects
    if event == cv2.EVENT_LBUTTONDOWN:
        clicks.append((x, y))
        cv2.circle(img_draw, (x, y), 4, (0, 0, 255), -1)

        if len(clicks) % 2 == 0:
            (x1, y1), (x2, y2) = clicks[-2], clicks[-1]
            x1, x2 = sorted((x1, x2))
            y1, y2 = sorted((y1, y2))
            rects.append((x1, y1, x2, y2))

            cv2.rectangle(img_draw, (x1, y1), (x2, y2), (0, 255, 0), 1)

            width_px = x2 - x1
            height_px = y2 - y1

            x_norm = x1 / w          # seat x normalized by WIDTH
            y_norm = y1 / h          # seat y normalized by HEIGHT
            name_width_h = width_px / h
            name_height_h = height_px / h

            print(f"Rect #{len(rects)}:")
            print(f"  x1={x1}, y1={y1}, x2={x2}, y2={y2}")
            print(f"  x_norm        = {x_norm:.4f}")
            print(f"  y_norm        = {y_norm:.4f}")
            print(f"  name_width_h  = {name_width_h:.4f}")
            print(f"  name_height_h = {name_height_h:.4f}")
            print()

            if len(rects) == N_SEATS:
                print("Collected all seats. Press any key in the image window to exit.")

        cv2.imshow("calibration", img_draw)

cv2.namedWindow("calibration", cv2.WINDOW_NORMAL)
cv2.imshow("calibration", img_draw)
cv2.setMouseCallback("calibration", on_mouse)

cv2.waitKey(0)
cv2.destroyAllWindows()

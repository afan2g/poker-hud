import os
import psutil
import win32gui
import win32ui
import win32con
import win32process
import numpy as np
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
import cv2
import pytesseract
import ctypes
import mss
from dataclasses import dataclass
import math

# 1. FORCE DPI AWARENESS
# Critical for accurate coordinates on Windows 10/11
try:
    ctypes.windll.shcore.SetProcessDpiAwareness(1)
except Exception:
    ctypes.windll.user32.SetProcessDPIAware()

# --- CONSTANTS ---
# Reference resolution (from your GIMP measurements)
REF_W = 1146
REF_H = 804

# Dimensions normalized (0.0 to 1.0)
NAME_W_PCT  = 99 / REF_W
NAME_H_PCT  = 36 / REF_H
STACK_H_PCT = 28 / REF_H

HMIN = 113
HMAX = 140
SMIN = 40
SMAX = 62
VMIN = 40
VMAX = 76
AMIN = 1000
AMAX = 50000
ASPMIN = 1.0
ASPMAX = 3.0

@dataclass
class Seat:
    angle: float
    x: int
    y: int
    w: int
    h: int


def assign_seats(frame, nameplates):
    """
    nameplates: list of (x, y, w, h)
    returns list of dicts: { 'seat': int, 'rect': (x,y,w,h), 'angle': float }
    """
    h, w = frame.shape[:2]
    cx, cy = w / 2.0, h / 2.0

    seats = []
    for (x, y, bw, bh) in nameplates:
        mx = x + bw / 2.0
        my = y + bh / 2.0
        angle = math.atan2(my - cy, mx - cx)  # -pi..pi
        seats.append({"angle": angle, "rect": (x, y, bw, bh)})

    # sort clockwise around table
    seats.sort(key=lambda s: s["angle"])

    # label S1..S8; you can rotate this list if you want a different starting seat
    for i, s in enumerate(seats, start=1):
        s["seat"] = i

    return seats


def get_name_roi(rect):
    """
    rect: (x, y, w, h) for the big nameplate.
    Returns (x1, y1, x2, y2) for the name text region.
    """
    x, y, w, h = rect
    y2 = y + int(0.6 * h)    # upper ~60%: tune this if needed
    return (x, y, x + w, y2)


def get_stack_roi(rect):
    """
    rect: (x, y, w, h) for the big nameplate.
    Returns (x1, y1, x2, y2) for the stack text region below.
    """
    x, y, w, h = rect
    y1 = y + int(0.61 * h)   # start a bit below name
    y2 = y + int(1.0 * h)   # extend a bit below plate bottom
    return (x, y1, x + w, y2)



def preprocess_for_ocr(roi):
    # Upscale 3x for better OCR accuracy on small fonts
    roi = cv2.resize(roi, None, fx=3, fy=3, interpolation=cv2.INTER_CUBIC)
    gray = cv2.cvtColor(roi, cv2.COLOR_BGR2GRAY)
    
    # Simple thresholding (Adjust 160 if text is too faint or too thick)
    _, thresh = cv2.threshold(gray, 160, 255, cv2.THRESH_BINARY)
    return thresh

def get_pids_by_name(proc_name: str):
    proc_name = proc_name.lower()
    pids = set()
    for p in psutil.process_iter(['pid', 'name', 'exe']):
        try:
            name = (p.info['name'] or "").lower()
            if proc_name in name:
                pids.add(p.info['pid'])
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            continue
    return pids

def get_windows_for_process_name(proc_name: str):
    target_pids = get_pids_by_name(proc_name)
    windows = []
    if not target_pids: return windows

    def enum_callback(hwnd, _):
        if not win32gui.IsWindowVisible(hwnd): return True
        _, pid = win32process.GetWindowThreadProcessId(hwnd)
        if pid in target_pids:
            title = win32gui.GetWindowText(hwnd)
            if title.strip():
                windows.append({"hwnd": hwnd, "pid": pid, "title": title})
        return True

    win32gui.EnumWindows(enum_callback, None)
    return windows

def capture_table_client(hwnd):
    # client rect in window coords
    cl, ct, cr, cb = win32gui.GetClientRect(hwnd)
    # convert client coords → screen coords
    (l, t) = win32gui.ClientToScreen(hwnd, (cl, ct))
    (r, b) = win32gui.ClientToScreen(hwnd, (cr, cb))

    w = r - l
    h = b - t
    if w <= 0 or h <= 0:
        return None

    monitor = {"left": l, "top": t, "width": w, "height": h}

    with mss.mss() as sct:
        shot = sct.grab(monitor)          # BGRA
        img = np.array(shot)[..., :3]     # BGR for OpenCV
        return img
def find_nameplates(frame):
    """
    Returns list of bounding rects for big nameplates:
    rect = (x, y, w, h)
    """

    h, w = frame.shape[:2]

    # 1) blur a bit to reduce noise
    blurred = cv2.GaussianBlur(frame, (5, 5), 0)

    # 2) BGR → HSV
    hsv = cv2.cvtColor(blurred, cv2.COLOR_BGR2HSV)

    # 3) threshold for dark gray-ish colors
    # tune these 2 ranges with a small script + trackbars if needed
    lower = np.array([HMIN, SMIN, VMIN], dtype=np.uint8)
    upper = np.array([HMAX, SMAX, VMAX], dtype=np.uint8)
    mask = cv2.inRange(hsv, lower, upper)

    # 4) close small gaps / holes
    kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (7, 7))
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel, iterations=2)

    # 5) find contours
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

    nameplates = []
    for cnt in contours:
        x, y, w_box, h_box = cv2.boundingRect(cnt)
        area = w_box * h_box
        aspect = w_box / float(h_box)

        if area < AMIN or area > AMAX:
            continue
        if aspect < ASPMIN or aspect > ASPMAX:  # wide but not crazy wide
            continue


        nameplates.append((x, y, w_box, h_box))

    return nameplates


def ocr_name(roi):
    if roi.size == 0:
        return ""
    img = preprocess_for_ocr(roi)
    config = "--psm 4 -c tessedit_char_whitelist=ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789 "
    return pytesseract.image_to_string(img, config=config).strip().replace("\n", "").replace("\r", "")

def ocr_stack(roi):
    if roi.size == 0:
        return ""
    img = preprocess_for_ocr(roi)
    config = "--psm 7 -c tessedit_char_whitelist=0123456789.,$"
    return pytesseract.image_to_string(img, config=config).strip().replace("\n", "").replace("\r", "")



def extract_players(frame):
    h, w = frame.shape[:2]

    nameplates = find_nameplates(frame)
    print("nameplates found:", len(nameplates))

    seats = assign_seats(frame, nameplates)
    print("seats assigned :", len(seats))

    players = []
    for s in seats:
        rect = s["rect"]
        seat_id = s["seat"]

        nx1, ny1, nx2, ny2 = get_name_roi(rect)
        sx1, sy1, sx2, sy2 = get_stack_roi(rect)

        # clamp to bounds
        nx1 = max(0, nx1); ny1 = max(0, ny1)
        nx2 = min(w, nx2); ny2 = min(h, ny2)
        sx1 = max(0, sx1); sy1 = max(0, sy1)
        sx2 = min(w, sx2); sy2 = min(h, sy2)

        name_roi  = frame[ny1:ny2, nx1:nx2]
        stack_roi = frame[sy1:sy2, sx1:sx2]

        # debug sizes
        # print(f"Seat {seat_id} name ROI shape:", name_roi.shape,
        #       "stack ROI shape:", stack_roi.shape)

        name  = ocr_name(name_roi)
        stack = ocr_stack(stack_roi)

        players.append({
            "seat": seat_id,
            "name": name,
            "stack": stack,
            "name_rect": (nx1, ny1, nx2, ny2),
            "stack_rect": (sx1, sy1, sx2, sy2),
        })

    print("players extracted:", len(players))
    return players


if __name__ == "__main__":
    PROCESS_NAME = "ClubWPT Gold.exe"
    print(f"Looking for windows belonging to: {PROCESS_NAME}")
    tables = get_windows_for_process_name(PROCESS_NAME)

    if not tables:
        print("No process found. Is the game running?")
    else:
        game_tables = [t for t in tables if "NLHE" in t['title']] or [tables[0]]

        for t in game_tables:
            print(f"Capturing: {t['title']}")
            frame = capture_table_client(t['hwnd'])
            if frame is None:
                print("Skipping (Frame was None, likely minimized or hidden)")
                continue

            players = extract_players(frame)

            # --- VISUALIZATION ---
            fig, ax = plt.subplots(figsize=(12, 8))
            ax.imshow(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))

            print("\n--- HUD DATA ---")
            for p in players:
                name = p["name"]
                stack = p["stack"]
                nx1, ny1, nx2, ny2 = p["name_rect"]
                sx1, sy1, sx2, sy2 = p["stack_rect"]

                print(f"Seat {p['seat']}: name={repr(name)}, stack={repr(stack)}")

                ax.add_patch(Rectangle((nx1, ny1), nx2 - nx1, ny2 - ny1,
                                       linewidth=2, edgecolor='red', facecolor='none'))
                ax.add_patch(Rectangle((sx1, sy1), sx2 - sx1, sy2 - sy1,
                                       linewidth=2, edgecolor='blue', facecolor='none'))
                ax.text(nx1, ny1 - 5, f"S{p['seat']}",
                        color='yellow', fontsize=10, weight='bold')

            plt.title(f"Captured: {t['title']}")
            plt.axis('off')
            plt.tight_layout()
            plt.show()

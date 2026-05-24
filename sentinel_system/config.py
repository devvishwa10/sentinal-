# ============================================
# config.py
# SENTINEL System - All Settings / Configuration
# Yahan se sab kuch control kar sakte ho
# ============================================

import os

# ─────────────────────────────────────────────
# VIDEO INPUT SETTINGS
# ─────────────────────────────────────────────
# 0 = default webcam, 1 = second camera
# Ya video file path dena: "videos/airport.mp4"
CAMERA_SOURCE = 0

# Frame size (resize for faster processing)
FRAME_WIDTH  = 960
FRAME_HEIGHT = 540

# FPS control - kitne frames per second process karne hain
# High-accuracy mode me smoothness ke liye moderate FPS best rehta hai.
TARGET_FPS = 18

# Video file mode: timer video ke seconds se chale (recommended)
VIDEO_USE_TIMELINE = True

# ─────────────────────────────────────────────
# YOLO MODEL SETTINGS
# ─────────────────────────────────────────────
# Model options: 'yolov8n.pt' (fast), 'yolov8s.pt', 'yolov8m.pt' (accurate)
# Accuracy profile: default ko yolov8s pe shift kiya (better precision/recall).
YOLO_MODEL = 'yolov8s.pt'

# Minimum confidence score (fallback)
DETECTION_CONFIDENCE = 0.25

# Person/object ko alag thresholds do:
# - Person high rakho => bag ko person label milne ka chance kam
# - Object low rakho  => bag recall better
PERSON_CONFIDENCE = 0.60
OBJECT_CONFIDENCE = 0.26
# Bohot chhote false person boxes ignore karo
PERSON_MIN_AREA_PX = 3500

# Pure YOLO+COCO mode:
# True = person + saari non-person COCO classes (recommended).
# False = compatibility mode (agar custom OBJECT_CLASSES dene ho).
DETECT_ALL_NON_PERSON = True

# ─── RISK FILTER ───────────────────────────────
# Detect: saari non-person COCO classes (mouse, bottle, bag, ...)
# Unattended alert: sirf HIGH_RISK (left-behind luggage)
RISK_FILTER_ENABLED = True
HIGH_RISK_CLASS_IDS = [24, 26, 28]   # backpack, handbag, suitcase
# Legacy keys (purane code ke liye)
OBJECT_CLASSES = HIGH_RISK_CLASS_IDS
UNATTENDED_MONITOR_ONLY = True

# Fallback line-box for YOLO-missed moving objects (motion-based).
SHOW_UNKNOWN_FALLBACK_BOXES = True
UNKNOWN_FALLBACK_MIN_AREA = 1400
UNKNOWN_FALLBACK_MAX_AREA_RATIO = 0.55
UNKNOWN_FALLBACK_IOU_SUPPRESS = 0.20

# Max detections per frame
MAX_DETECTIONS = 110

# YOLO inference size. (Ultralytics letterbox internally karega; frame resize distortion se bachne ke liye
# RESIZE_FRAME_FOR_YOLO ko False rakhna kabhi-kabhi better hota hai.)
# Chhote bags ke liye thoda bada imgsz recall badhata hai (CPU pe thoda slow).
# Balanced high-accuracy setting (1280 se thoda faster, quality near-similar)
YOLO_IMGSZ = 960

# YOLO NMS IoU — neeche = zyada overlapping boxes retain (person+bag paas ho to dono bachen)
YOLO_NMS_IOU = 0.60

# Agar person aur bag/bottle/book bbox bahut overlap ho aur person confidence
# object se kaafi better na ho, to person ko suppress kar do.
PERSON_OBJECT_CONFLICT_IOU = 0.62
PERSON_SUPPRESS_MARGIN = 0.07

# Frame ko pehle resize/denoise karna (speed vs accuracy trade-off)
RESIZE_FRAME_FOR_YOLO = True
# Blur chhote / soft bags ko YOLO se gira deta hai — bag ke liye False behtar.
APPLY_GAUSSIAN_BLUR = False
GAUSSIAN_BLUR_KERNEL = 3

# Class names YOLO model ke native COCO labels se aayenge.
CLASS_NAMES = {}
PERSON_CLASS = 0

# ─────────────────────────────────────────────
# TRACKING SETTINGS (Deep SORT)
# ─────────────────────────────────────────────
MAX_AGE         = 20   # Ghost tracks jaldi expire
MIN_HITS        = 3    # False tracks kam, stable IDs better
IOU_THRESHOLD   = 0.25

# Deep SORT kabhi class_id galat/purana rakh leta (bag ko Person dikhai dena).
# Har frame YOLO bbox se IoU match karke label sync karo.
TRACK_SYNC_CLASS_FROM_YOLO = True
# Neeche = SORT bbox thoda drift ho to bhi YOLO se class chipak jaye
TRACK_LABEL_SYNC_IOU = 0.20
# IoU sync fail ho to centroid se fallback (pixels)
TRACK_SYNC_CENTROID_FALLBACK_PX = 90

# ─────────────────────────────────────────────
# PERSON-OBJECT ASSOCIATION
# ─────────────────────────────────────────────
# Person-object "owner near" — bbox edge distance (centroid se zyada accurate)
# Threshold = frame width * ratio (actual frame size se auto-scale)
ASSOCIATION_DISTANCE_RATIO = 0.20
# Person bbox thoda expand (pair me bag pair ke paas ho to match ho)
ASSOCIATION_PERSON_EXPAND_RATIO = 0.12
# Dono boxes overlap ho to hamesha "near" (same cluster)
ASSOCIATION_IOU_NEAR = 0.02

# ─────────────────────────────────────────────
# UNATTENDED OBJECT LOGIC
# ─────────────────────────────────────────────
# Kitne seconds baad object "unattended" declare ho
UNATTENDED_THRESHOLD_SECONDS = 60   # 1 minute
# Real deployment mein: 120 to 300 seconds (2-5 min)

# Agar owner wapas aaye to timer reset ho jayega
TIMER_RESET_ON_OWNER_RETURN = True

# Tracking flicker: owner 2-3 sec ke liye gayab dikhe to timer turant start na ho
OWNER_ABSENCE_GRACE_SECONDS = 2.5

# ─────────────────────────────────────────────
# ALERT SETTINGS
# ─────────────────────────────────────────────
ENABLE_SOUND_ALERT    = True
ENABLE_POPUP_ALERT    = True
ENABLE_SNAPSHOT       = True
ENABLE_EMAIL_ALERT    = True  # True karo jab Gmail setup ho jaye

# Gmail alert (photo attachment ke sath)
# Setup guide: sentinel_system/email_setup.txt
# Env vars bhi use kar sakte ho: SENTINEL_EMAIL_SENDER, SENTINEL_EMAIL_PASSWORD, SENTINEL_EMAIL_RECEIVER
def _email_cfg(key, default):
    return os.environ.get(key, default).strip() or default

EMAIL_SENDER   = _email_cfg("SENTINEL_EMAIL_SENDER", "mr.money9528@gmail.com")
EMAIL_PASSWORD = _email_cfg("SENTINEL_EMAIL_PASSWORD", "nvbg bhyg wmkf jdba")
EMAIL_RECEIVER = _email_cfg("SENTINEL_EMAIL_RECEIVER", "devvishwa22@gmail.com")
SMTP_SERVER    = "smtp.gmail.com"
SMTP_PORT      = 587

# Snapshot save folder
SNAPSHOT_DIR = "snapshots"
os.makedirs(SNAPSHOT_DIR, exist_ok=True)

# Alert cooldown - ek hi object ke liye baar baar alert na aaye (seconds)
ALERT_COOLDOWN_SECONDS = 30

# ─────────────────────────────────────────────
# DISPLAY SETTINGS
# ─────────────────────────────────────────────
WINDOW_NAME = "SENTINEL - Unattended Object Detection"

# Bounding box colors (BGR format for OpenCV)
COLOR_PERSON      = (255, 200, 0)    # Blue-Yellow
COLOR_OBJECT_SAFE = (0, 200, 0)      # Green - owner paas hai
COLOR_OBJECT_WARN = (0, 165, 255)    # Orange - owner door ja raha
COLOR_OBJECT_ALERT= (0, 0, 255)      # Red - unattended!
COLOR_ASSOC_LINE  = (200, 200, 0)    # Dashed line color

# Show/Hide overlays
SHOW_TRACKING_ID    = True
SHOW_CONFIDENCE     = True
SHOW_TIMER_BAR      = True
SHOW_ASSOC_LINES    = True
SHOW_FPS            = True

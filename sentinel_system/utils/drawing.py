# ============================================
# utils/drawing.py
# SENTINEL - Modern UI Drawing
# Sleek, professional security dashboard look
# ============================================

import cv2
import numpy as np
import config

# ─── Modern Color Palette (BGR) ───────────────────
C_ACCENT    = (255, 180, 60)    # Cyan-teal
C_PRIMARY   = (255, 140, 0)     # Orange accent
C_GREEN     = (80, 220, 100)    # Soft green - safe
C_ORANGE    = (60, 165, 255)    # Amber - warning
C_RED       = (60, 60, 255)     # Alert red
C_WHITE     = (255, 255, 255)
C_LIGHT     = (220, 220, 220)
C_GRAY      = (140, 140, 140)
C_DARK      = (50, 50, 55)
C_PERSON    = (255, 200, 80)    # Warm gold for persons
C_LINE      = (120, 200, 180)   # Mint association line


def get_object_color(status):
    """Status ke hisaab se color"""
    return {
        'ATTENDED':   C_GREEN,
        'TIMING':     C_ORANGE,
        'UNATTENDED': C_RED,
    }.get(status, C_LIGHT)


def draw_person(frame, person):
    """Person bounding box - clean, minimal"""
    x1, y1, x2, y2 = person['bbox']
    color = C_PERSON

    # Outer glow (subtle)
    pad = 2
    cv2.rectangle(frame, (x1 - pad, y1 - pad), (x2 + pad, y2 + pad),
                  (50, 40, 30), 1)

    # Main box - 2px clean line
    cv2.rectangle(frame, (x1, y1), (x2, y2), color, 2)

    # Small corner markers (modern look)
    corner_len = 14
    for (cx, cy, dx, dy) in [(x1, y1, 1, 1), (x2, y1, -1, 1),
                             (x1, y2, 1, -1), (x2, y2, -1, -1)]:
        cv2.line(frame, (cx, cy), (cx + dx * corner_len, cy), color, 2)
        cv2.line(frame, (cx, cy), (cx, cy + dy * corner_len), color, 2)

    # Label - pill style
    label = f"  Person #{person.get('track_id','?')}  "
    _draw_modern_label(frame, label, x1, y1 - 2, color, C_DARK)

    return frame


def draw_detected_object(frame, obj):
    """Harmless detections — grey box, no timer / no unattended."""
    x1, y1, x2, y2 = obj["bbox"]
    color = C_GRAY
    cv2.rectangle(frame, (x1, y1), (x2, y2), color, 1)
    tid = obj.get("track_id", "?")
    cname = obj.get("class_name", "Object")
    label = f"  {cname} #{tid} (safe)  "
    _draw_modern_label(frame, label, x1, y1 - 2, color, (40, 40, 45))
    return frame


def draw_object(frame, obj, timer_percent):
    """Object box + status + timer - polished look"""
    x1, y1, x2, y2 = obj['bbox']
    status = obj.get('status', 'ATTENDED')
    color = get_object_color(status)

    # Box thickness based on status
    thick = 3 if status == 'UNATTENDED' else 2

    # Glow for UNATTENDED
    if status == 'UNATTENDED':
        pulse = 0.15 + 0.1 * abs(np.sin(cv2.getTickCount() / cv2.getTickFrequency() * 4))
        glow = frame.copy()
        cv2.rectangle(glow, (x1 - 3, y1 - 3), (x2 + 3, y2 + 3), C_RED, 4)
        cv2.addWeighted(glow, pulse, frame, 1 - pulse, 0, frame)

    # Main box
    cv2.rectangle(frame, (x1, y1), (x2, y2), color, thick)

    # Corner brackets
    corner_len = 16
    for (cx, cy, dx, dy) in [(x1, y1, 1, 1), (x2, y1, -1, 1),
                             (x1, y2, 1, -1), (x2, y2, -1, -1)]:
        cv2.line(frame, (cx, cy), (cx + dx * corner_len, cy), color, 2)
        cv2.line(frame, (cx, cy), (cx, cy + dy * corner_len), color, 2)

    # Status dot
    dot_x, dot_y = x2 - 8, y1 + 10
    dot_color = {'ATTENDED': C_GREEN, 'TIMING': C_ORANGE, 'UNATTENDED': C_RED}[status]
    cv2.circle(frame, (dot_x, dot_y), 4, (30, 30, 30), -1)
    cv2.circle(frame, (dot_x, dot_y), 3, dot_color, -1)

    # Label
    tid = obj.get('track_id', '?')
    cname = obj.get('class_name', 'Object')
    label = f"  {cname} #{tid}  "
    _draw_modern_label(frame, label, x1, y1 - 2, color, (30, 30, 35))

    # Status badge top-right
    cv2.putText(frame, status, (x2 - 88, y1 + 14),
                cv2.FONT_HERSHEY_SIMPLEX, 0.45, dot_color, 1, cv2.LINE_AA)

    # Timer below box
    elapsed = obj.get('elapsed_time', 0)
    thresh = config.UNATTENDED_THRESHOLD_SECONDS
    timer_text = f"{elapsed:.1f}s / {thresh}s"
    cv2.putText(frame, timer_text, (x1, y2 + 18),
                cv2.FONT_HERSHEY_SIMPLEX, 0.48, C_LIGHT, 1, cv2.LINE_AA)

    # Timer progress bar - modern gradient style
    if config.SHOW_TIMER_BAR:
        bar_x, bar_y = x1, y2 + 26
        bar_w, bar_h = x2 - x1, 8
        # Track
        cv2.rectangle(frame, (bar_x, bar_y), (bar_x + bar_w, bar_y + bar_h),
                      (35, 35, 40), -1)
        cv2.rectangle(frame, (bar_x, bar_y), (bar_x + bar_w, bar_y + bar_h),
                      (80, 80, 90), 1)
        # Fill
        fill_w = int(bar_w * min(timer_percent, 1.0))
        if fill_w > 0:
            cv2.rectangle(frame, (bar_x, bar_y),
                          (bar_x + fill_w, bar_y + bar_h), color, -1)

    return frame


def _draw_modern_label(frame, text, x, y, fg_color, bg_color):
    """Pill-shaped label with padding"""
    font = cv2.FONT_HERSHEY_SIMPLEX
    scale, thick = 0.52, 1
    (tw, th), _ = cv2.getTextSize(text, font, scale, thick)
    pad_x, pad_y = 10, 6
    lx1 = max(0, x)
    ly1 = max(0, y - th - pad_y)
    lx2 = lx1 + tw + pad_x * 2
    ly2 = ly1 + th + pad_y * 2
    # Background
    cv2.rectangle(frame, (lx1, ly1), (lx2, ly2), bg_color, -1)
    cv2.rectangle(frame, (lx1, ly1), (lx2, ly2), fg_color, 1)
    # Text
    cv2.putText(frame, text, (lx1 + pad_x, ly2 - pad_y - 2),
                font, scale, fg_color, thick, cv2.LINE_AA)


def draw_association_line(frame, person, obj):
    """Person-object link - smooth dashed line"""
    if not config.SHOW_ASSOC_LINES:
        return frame
    p_cx, p_cy = person['centroid']
    o_cx, o_cy = obj['centroid']
    _draw_dashed_line(frame, (p_cx, p_cy), (o_cx, o_cy), C_LINE, 1, 10)
    # Endpoint dots
    cv2.circle(frame, (p_cx, p_cy), 3, C_LINE, -1)
    cv2.circle(frame, (o_cx, o_cy), 3, C_LINE, -1)
    return frame


def draw_alert_overlay(frame, obj):
    """Dramatic warning overlay - security alert style"""
    h, w = frame.shape[:2]

    # Pulsing red border
    pulse = 0.6 + 0.4 * abs(np.sin(cv2.getTickCount() / cv2.getTickFrequency() * 5))
    border_thick = int(6 + 4 * pulse)
    cv2.rectangle(frame, (0, 0), (w, h), C_RED, border_thick)

    # Top banner - dark gradient
    banner_h = 60
    overlay = frame.copy()
    cv2.rectangle(overlay, (0, 0), (w, banner_h), (20, 20, 35), -1)
    cv2.addWeighted(overlay, 0.85, frame, 0.15, 0, frame)

    # Red accent bar
    cv2.rectangle(frame, (0, 0), (w, 4), C_RED, -1)

    # Warning text
    msg = f"  UNATTENDED: {obj['class_name'].upper()}  |  ID: {obj['track_id']}  |  {obj['elapsed_time']:.0f}s  "
    cv2.putText(frame, msg, (20, 42),
                cv2.FONT_HERSHEY_DUPLEX, 0.85, C_WHITE, 2, cv2.LINE_AA)
    cv2.putText(frame, "  WARNING  ", (w - 200, 42),
                cv2.FONT_HERSHEY_DUPLEX, 0.65, C_RED, 1, cv2.LINE_AA)

    return frame


def draw_hud(frame, persons, objects, fps, monitored_objects=None):
    """Modern glassmorphism-style HUD"""
    h, w = frame.shape[:2]
    if not config.SHOW_FPS:
        return frame

    if monitored_objects is None:
        monitored_objects = objects

    # Panel dimensions
    panel_w, panel_h = 260, 136
    px, py = 12, h - panel_h - 12

    # Blur for glass effect
    roi = frame[py:py + panel_h, px:px + panel_w].copy()
    roi = cv2.GaussianBlur(roi, (31, 31), 0)
    overlay = frame.copy()
    overlay[py:py + panel_h, px:px + panel_w] = roi
    cv2.addWeighted(overlay, 0.3, frame, 0.7, 0, frame)

    # Dark panel with border
    cv2.rectangle(frame, (px, py), (px + panel_w, py + panel_h),
                  (25, 28, 35), -1)
    cv2.rectangle(frame, (px, py), (px + panel_w, py + panel_h),
                  (80, 100, 120), 1)

    # Accent line left
    cv2.rectangle(frame, (px, py), (px + 4, py + panel_h), C_ACCENT, -1)

    n_persons = len(persons)
    n_detected = len(objects)
    n_monitored = len(monitored_objects)
    n_unattended = len([o for o in monitored_objects if o.get('status') == 'UNATTENDED'])

    # Stats rows
    rows = [
        (f"FPS", f"{fps:.1f}", C_ACCENT),
        (f"Persons", str(n_persons), C_PERSON),
        (f"Detected", str(n_detected), C_LIGHT),
        (f"High-risk", str(n_monitored), C_GREEN),
        (f"Unattended", str(n_unattended), C_RED if n_unattended > 0 else C_GRAY),
    ]
    for i, (label, val, col) in enumerate(rows):
        yy = py + 32 + i * 20
        cv2.putText(frame, label + ":", (px + 16, yy),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.5, C_GRAY, 1, cv2.LINE_AA)
        cv2.putText(frame, val, (px + 140, yy),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.55, col, 1, cv2.LINE_AA)

    # Title
    cv2.putText(frame, "SENTINEL", (px + 16, py + 22),
                cv2.FONT_HERSHEY_SIMPLEX, 0.6, C_ACCENT, 1, cv2.LINE_AA)

    # Top-right badge
    badge_x = w - 150
    cv2.rectangle(frame, (badge_x, 8), (w - 8, 36), (25, 28, 35), -1)
    cv2.rectangle(frame, (badge_x, 8), (w - 8, 36), (80, 100, 120), 1)
    cv2.putText(frame, "LIVE", (badge_x + 8, 28),
                cv2.FONT_HERSHEY_SIMPLEX, 0.5, C_GREEN, 1, cv2.LINE_AA)
    cv2.circle(frame, (badge_x + 70, 22), 4, C_GREEN, -1)
    cv2.putText(frame, "v1.0", (badge_x + 88, 28),
                cv2.FONT_HERSHEY_SIMPLEX, 0.4, C_GRAY, 1, cv2.LINE_AA)

    return frame


# ─── Helpers ─────────────────────────────────────
def draw_fallback_box(frame, bbox, label="Unknown / Missed"):
    """Thin line-box for motion region not matched by detector."""
    x1, y1, x2, y2 = bbox
    line_color = (180, 180, 180)
    cv2.rectangle(frame, (x1, y1), (x2, y2), line_color, 1)
    cv2.putText(
        frame,
        label,
        (x1, max(12, y1 - 6)),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.45,
        line_color,
        1,
        cv2.LINE_AA,
    )
    return frame



def _draw_dashed_line(frame, pt1, pt2, color, thickness=1, gap=10):
    """Smooth dashed line"""
    x1, y1 = pt1
    x2, y2 = pt2
    dist = np.sqrt((x2 - x1)**2 + (y2 - y1)**2)
    if dist < 1:
        return
    dx = (x2 - x1) / dist
    dy = (y2 - y1) / dist
    pos, draw = 0, True
    while pos < dist:
        end = min(pos + gap, dist)
        if draw:
            p1 = (int(x1 + dx * pos), int(y1 + dy * pos))
            p2 = (int(x1 + dx * end), int(y1 + dy * end))
            cv2.line(frame, p1, p2, color, thickness)
        pos += gap
        draw = not draw

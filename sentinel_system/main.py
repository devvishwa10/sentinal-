# ============================================
# main.py
# SENTINEL - Unattended Object Detection System
# ENTRY POINT — Yahan se sab kuch start hota hai
#
# Run karo:  python main.py
# Webcam:    python main.py --source 0
# Video:     python main.py --source videos/test.mp4
# ============================================

import cv2
import time
import argparse
import sys
import os
from datetime import datetime

# ── Project root ko path mein add karo (kisi bhi folder se run karne ke liye) ──
_project_root = os.path.dirname(os.path.abspath(__file__))
if _project_root not in sys.path:
    sys.path.insert(0, _project_root)
os.chdir(_project_root)  # Working directory = sentinel_system

# ── Local modules ──────────────────────────
# Support both:
# - running as a script:      python sentinel_system/main.py
# - running as a module:      python -m sentinel_system.main
try:
    # Script-style imports (cwd = sentinel_system)
    import config
    from modules.video_input import VideoInput
    from modules.frame_processor import FrameProcessor
    from modules.object_detector import ObjectDetector
    from modules.object_tracker import ObjectTracker
    from modules.association import PersonObjectAssociation
    from modules.unattended_logic import UnattendedLogic
    from modules.alert_system import AlertSystem
    from utils.drawing import (
        draw_person,
        draw_object,
        draw_detected_object,
        draw_association_line,
        draw_alert_overlay,
        draw_hud,
        draw_fallback_box,
    )
    from utils.risk_filter import split_by_risk, get_high_risk_class_names
except ModuleNotFoundError:
    # Package-style imports (python -m sentinel_system.main)
    from sentinel_system import config
    from sentinel_system.modules.video_input import VideoInput
    from sentinel_system.modules.frame_processor import FrameProcessor
    from sentinel_system.modules.object_detector import ObjectDetector
    from sentinel_system.modules.object_tracker import ObjectTracker
    from sentinel_system.modules.association import PersonObjectAssociation
    from sentinel_system.modules.unattended_logic import UnattendedLogic
    from sentinel_system.modules.alert_system import AlertSystem
    from sentinel_system.utils.drawing import (
        draw_person,
        draw_object,
        draw_detected_object,
        draw_association_line,
        draw_alert_overlay,
        draw_hud,
        draw_fallback_box,
    )
    from sentinel_system.utils.risk_filter import split_by_risk, get_high_risk_class_names


def parse_args():
    parser = argparse.ArgumentParser(description='SENTINEL - Unattended Object Detection')
    parser.add_argument('--source',    default=None,
                        help='Camera index (0,1) ya video file path')
    parser.add_argument('--source-dir', default=None,
                        help='Folder path jisme multiple video files ho (batch mode)')
    parser.add_argument('--threshold', type=int, default=None,
                        help='Unattended timer threshold (seconds)')
    parser.add_argument('--no-display', action='store_true',
                        help='Display window na dikha (headless mode)')
    return parser.parse_args()


def _bbox_iou(a, b):
    ax1, ay1, ax2, ay2 = a
    bx1, by1, bx2, by2 = b
    ix1, iy1 = max(ax1, bx1), max(ay1, by1)
    ix2, iy2 = min(ax2, bx2), min(ay2, by2)
    iw, ih = max(0, ix2 - ix1), max(0, iy2 - iy1)
    inter = iw * ih
    area_a = max(0, ax2 - ax1) * max(0, ay2 - ay1)
    area_b = max(0, bx2 - bx1) * max(0, by2 - by1)
    return inter / (area_a + area_b - inter + 1e-6)


def _get_fallback_motion_boxes(frame, known_boxes, bg_subtractor):
    if not getattr(config, "SHOW_UNKNOWN_FALLBACK_BOXES", True):
        return []

    fg = bg_subtractor.apply(frame)
    fg = cv2.medianBlur(fg, 5)
    _, fg = cv2.threshold(fg, 220, 255, cv2.THRESH_BINARY)
    kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (3, 3))
    fg = cv2.morphologyEx(fg, cv2.MORPH_OPEN, kernel, iterations=1)
    fg = cv2.dilate(fg, kernel, iterations=2)

    contours, _ = cv2.findContours(fg, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    h, w = frame.shape[:2]
    min_area = int(getattr(config, "UNKNOWN_FALLBACK_MIN_AREA", 1400))
    max_area = int(w * h * float(getattr(config, "UNKNOWN_FALLBACK_MAX_AREA_RATIO", 0.55)))
    iou_sup = float(getattr(config, "UNKNOWN_FALLBACK_IOU_SUPPRESS", 0.20))

    out = []
    for cnt in contours:
        area = cv2.contourArea(cnt)
        if area < min_area or area > max_area:
            continue
        x, y, bw, bh = cv2.boundingRect(cnt)
        box = [x, y, x + bw, y + bh]
        if any(_bbox_iou(box, kb) >= iou_sup for kb in known_boxes):
            continue
        out.append(box)
    return out


def _format_mmss(seconds_value):
    total = max(0, int(seconds_value))
    mm = total // 60
    ss = total % 60
    return f"{mm:02d}:{ss:02d}"


def _resolve_source(value):
    try:
        return int(value)
    except (ValueError, TypeError):
        return value


def _iter_video_files(folder_path):
    exts = {".mp4", ".avi", ".mov", ".mkv", ".wmv", ".flv", ".m4v", ".webm"}
    entries = []
    for name in sorted(os.listdir(folder_path)):
        full = os.path.join(folder_path, name)
        if os.path.isfile(full) and os.path.splitext(name)[1].lower() in exts:
            entries.append(full)
    return entries


def _run_single_source(args, source_value):
    config.CAMERA_SOURCE = source_value
    if args.threshold is not None:
        config.UNATTENDED_THRESHOLD_SECONDS = args.threshold

    # ── Initialize all modules ───────────────
    print("\n[SENTINEL] Initializing modules...\n")

    video_input  = VideoInput()
    frame_proc   = FrameProcessor()
    detector     = ObjectDetector()
    tracker      = ObjectTracker()
    associator   = PersonObjectAssociation()
    if getattr(config, "RISK_FILTER_ENABLED", True):
        risk_names = get_high_risk_class_names(detector.model_class_names)
        print("[SENTINEL] Risk filter ON — detect: all objects | unattended: high-risk only")
        print(f"[SENTINEL] High-risk classes: {risk_names}")
    # ── Open camera ─────────────────────────
    video_input.open()
    source_fps = max(video_input.get_fps(), 1.0)
    is_video_file = not isinstance(source_value, int)
    total_frames = video_input.get_frame_count() if is_video_file else 0
    use_video_timeline = is_video_file and getattr(config, "VIDEO_USE_TIMELINE", True)

    timer_logic  = UnattendedLogic(use_video_timeline=use_video_timeline)
    alert_system = AlertSystem()
    bg_subtractor = cv2.createBackgroundSubtractorMOG2(
        history=250, varThreshold=28, detectShadows=False
    )

    # ── FPS tracking ────────────────────────
    fps_start  = time.time()
    fps_count  = 0
    fps        = 0.0
    frame_num  = 0

    print("\n[SENTINEL] System running! Press Q to quit.\n")
    if is_video_file:
        duration_s = total_frames / source_fps if total_frames > 0 else 0
        print(
            f"[SENTINEL] Video mode: {total_frames} frames (~{_format_mmss(duration_s)}). "
            "Poori video process hone me time lagega — Q mat dabao jab tak "
            "'Video ended' na dikhe."
        )
    unattended_events = []

    while True:
        loop_start = time.time()
        # ════════════════════════════════════
        # STEP 1: Read frame from webcam
        # ════════════════════════════════════
        ret, frame = video_input.read()
        if not ret:
            print("[SENTINEL] Video ended / Camera disconnected.")
            break

        frame_num += 1
        timeline_s = frame_num / source_fps if use_video_timeline else None

        if is_video_file and total_frames > 0 and frame_num % 60 == 0:
            pct = (frame_num / total_frames) * 100.0
            print(
                f"[SENTINEL] Progress: {frame_num}/{total_frames} "
                f"({pct:.1f}%) video={_format_mmss(timeline_s)}"
            )

        # ════════════════════════════════════
        # STEP 2: Process frame
        # ════════════════════════════════════
        frame = frame_proc.process(frame)

        # ════════════════════════════════════
        # STEP 3: YOLO Detection
        # ════════════════════════════════════
        detections = detector.detect(frame)
        persons_det, objects_det = detector.split_detections(detections)

        # ════════════════════════════════════
        # STEP 4: Deep SORT Tracking
        # Track persons and objects separately
        # ════════════════════════════════════
        all_tracked    = tracker.update(detections, frame)
        tracked_persons = [t for t in all_tracked if t["class_id"] == config.PERSON_CLASS]
        if getattr(config, "DETECT_ALL_NON_PERSON", False):
            tracked_objects = [t for t in all_tracked if t["class_id"] != config.PERSON_CLASS]
        else:
            tracked_objects = [t for t in all_tracked if t["class_id"] in getattr(config, "OBJECT_CLASSES", [])]

        # ════════════════════════════════════
        # STEP 5: Person-Object Association
        # ════════════════════════════════════
        associator.set_frame_size(frame.shape[1], frame.shape[0])
        tracked_objects = associator.associate(tracked_persons, tracked_objects)

        high_risk_objects, harmless_objects = split_by_risk(tracked_objects)

        # ════════════════════════════════════
        # STEP 6: Unattended Timer (sirf high-risk; harmless = no timer)
        # ════════════════════════════════════
        high_risk_objects = timer_logic.update(
            high_risk_objects, timeline_seconds=timeline_s
        )
        for o in harmless_objects:
            o["status"] = "HARMLESS"
            o["elapsed_time"] = 0.0
            o["is_new_alert"] = False

        # ════════════════════════════════════
        # STEP 7: Alert System
        # ════════════════════════════════════
        any_alert = False
        for obj in high_risk_objects:
            if obj.get('is_new_alert', False):
                alert_system.trigger(obj, frame)
                event_time_s = frame_num / source_fps
                unattended_events.append(
                    {
                        "track_id": obj.get("track_id"),
                        "class_name": obj.get("class_name", "Unknown"),
                        "time_s": event_time_s,
                    }
                )
                print(
                    f"[SENTINEL] UNATTENDED detected | "
                    f"object={obj.get('class_name', 'Unknown')} "
                    f"id={obj.get('track_id')} "
                    f"time={_format_mmss(event_time_s)}"
                )

            if obj.get('status') == 'UNATTENDED':
                any_alert = True

        display_objects = high_risk_objects + harmless_objects

        # ════════════════════════════════════
        # DRAWING on frame
        # ════════════════════════════════════
        if not args.no_display:
            known_boxes = [p["bbox"] for p in tracked_persons] + [o["bbox"] for o in display_objects]
            fallback_boxes = _get_fallback_motion_boxes(frame, known_boxes, bg_subtractor)

            for person in tracked_persons:
                draw_person(frame, person)

            for obj in harmless_objects:
                draw_detected_object(frame, obj)

            for obj in high_risk_objects:
                t_pct = timer_logic.get_timer_percent(obj['track_id'])
                draw_object(frame, obj, t_pct)

                if obj.get('owner_near') and obj.get('owner_id') is not None:
                    owner = next((p for p in tracked_persons
                                  if p.get('track_id') == obj['owner_id']), None)
                    if owner:
                        draw_association_line(frame, owner, obj)

            for fb in fallback_boxes:
                draw_fallback_box(frame, fb)

            if any_alert:
                for obj in high_risk_objects:
                    if obj.get('status') == 'UNATTENDED':
                        draw_alert_overlay(frame, obj)
                        break

            fps_count += 1
            if time.time() - fps_start >= 1.0:
                fps       = fps_count / (time.time() - fps_start)
                fps_count = 0
                fps_start = time.time()

            draw_hud(frame, tracked_persons, display_objects, fps, high_risk_objects)

            # Show frame
            cv2.imshow(config.WINDOW_NAME, frame)

        # ════════════════════════════════════
        # KEYBOARD CONTROLS
        # ════════════════════════════════════
        if is_video_file and not args.no_display:
            # Video ko real-time jaisa dikhane ke liye frame delay
            delay_ms = max(1, int(1000 / source_fps))
        else:
            delay_ms = 1
        key = cv2.waitKey(delay_ms) & 0xFF

        if key == ord('q') or key == 27:   # Q or ESC — quit
            print("[SENTINEL] Exiting...")
            break

        elif key == ord('r'):              # R — reset all timers
            timer_logic.timers.clear()
            print("[SENTINEL] All timers reset.")

        elif key == ord('s'):              # S — manual screenshot
            ts       = time.strftime("%Y%m%d_%H%M%S")
            fname    = os.path.join(config.SNAPSHOT_DIR, f"manual_{ts}.jpg")
            cv2.imwrite(fname, frame)
            print(f"[SENTINEL] Screenshot saved: {fname}")

        elif key == ord('+') or key == ord('='):   # + increase threshold
            config.UNATTENDED_THRESHOLD_SECONDS += 5
            timer_logic.set_threshold(config.UNATTENDED_THRESHOLD_SECONDS)

        elif key == ord('-'):                       # - decrease threshold
            config.UNATTENDED_THRESHOLD_SECONDS = max(5,
                config.UNATTENDED_THRESHOLD_SECONDS - 5)
            timer_logic.set_threshold(config.UNATTENDED_THRESHOLD_SECONDS)

        # ── Efficiency: target FPS throttle (GUI smoothness + CPU load) ──
        # Without throttling, YOLO may run much faster than needed and cause UI lag.
        loop_elapsed = time.time() - loop_start
        target_period = 1.0 / max(1, int(getattr(config, "TARGET_FPS", 25)))
        if loop_elapsed < target_period:
            time.sleep(target_period - loop_elapsed)

    # ── Cleanup ─────────────────────────────
    video_input.release()
    cv2.destroyAllWindows()
    report_path = None
    if is_video_file:
        print("\n" + "=" * 55)
        print("[SENTINEL] VIDEO ANALYSIS REPORT")
        print(f"Source: {source_value}")
        print(f"Total unattended events: {len(unattended_events)}")
        if unattended_events:
            print("Result: UNATTENDED object(s) found")
        else:
            print("Result: No unattended object found")

        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        report_path = os.path.join(config.SNAPSHOT_DIR, f"video_report_{ts}.txt")
        with open(report_path, "w", encoding="utf-8") as report_file:
            report_file.write("SENTINEL - Video Analysis Report\n")
            report_file.write("=" * 40 + "\n")
            report_file.write(f"Source: {source_value}\n")
            report_file.write(f"Total unattended events: {len(unattended_events)}\n")
            report_file.write(
                "Result: "
                + ("UNATTENDED object(s) found" if unattended_events else "No unattended object found")
                + "\n\n"
            )
            if unattended_events:
                report_file.write("Events:\n")
                for idx, event in enumerate(unattended_events, start=1):
                    report_file.write(
                        f"{idx}. time={_format_mmss(event['time_s'])} | "
                        f"class={event['class_name']} | id={event['track_id']}\n"
                    )
        print(f"Report saved: {report_path}")
        print("=" * 55)
    print("[SENTINEL] System shut down. Goodbye.")
    return {
        "source": source_value,
        "event_count": len(unattended_events),
        "result": "UNATTENDED object(s) found" if unattended_events else "No unattended object found",
        "report_path": report_path,
    }


def main():
    args = parse_args()

    print("=" * 55)
    print("   SENTINEL - Unattended Object Detection System")
    print("   Press  Q  to quit")
    print("   Press  R  to reset all timers")
    print("   Press  S  to save screenshot")
    print("   Press +/- to adjust timer threshold")
    print("=" * 55)

    if args.source is not None and args.source_dir:
        print("[SENTINEL] Error: --source aur --source-dir ek saath mat do.")
        sys.exit(1)

    if args.source_dir:
        source_dir = os.path.abspath(args.source_dir)
        if not os.path.isdir(source_dir):
            print(f"[SENTINEL] Error: folder nahi mila: {source_dir}")
            sys.exit(1)

        video_files = _iter_video_files(source_dir)
        if not video_files:
            print(f"[SENTINEL] Error: is folder me video files nahi mili: {source_dir}")
            sys.exit(1)

        print(f"\n[SENTINEL] Batch mode started. Total videos: {len(video_files)}")
        batch_results = []
        for idx, video_path in enumerate(video_files, start=1):
            print("\n" + "-" * 55)
            print(f"[SENTINEL] Processing video {idx}/{len(video_files)}: {video_path}")
            print("-" * 55)
            batch_results.append(_run_single_source(args, video_path))

        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        batch_report = os.path.join(config.SNAPSHOT_DIR, f"batch_report_{ts}.txt")
        with open(batch_report, "w", encoding="utf-8") as f:
            f.write("SENTINEL - Batch Video Analysis Report\n")
            f.write("=" * 44 + "\n")
            f.write(f"Folder: {source_dir}\n")
            f.write(f"Total videos: {len(batch_results)}\n\n")
            for idx, item in enumerate(batch_results, start=1):
                f.write(
                    f"{idx}. source={item['source']} | "
                    f"events={item['event_count']} | result={item['result']}\n"
                )
                if item["report_path"]:
                    f.write(f"   report={item['report_path']}\n")

        flagged = sum(1 for x in batch_results if x["event_count"] > 0)
        print("\n" + "=" * 55)
        print("[SENTINEL] BATCH SUMMARY")
        print(f"Total videos: {len(batch_results)}")
        print(f"Videos with unattended events: {flagged}")
        print(f"Batch report saved: {batch_report}")
        print("=" * 55)
        return

    source_value = _resolve_source(args.source) if args.source is not None else config.CAMERA_SOURCE
    _run_single_source(args, source_value)


if __name__ == '__main__':
    main()

# ============================================
# modules/object_tracker.py
# MODULE 4: Object Tracking (Deep SORT)
# Har object ko unique ID assign karo
# ============================================

import math

from deep_sort_realtime.deepsort_tracker import DeepSort
import config


def _bbox_area(bbox):
    x1, y1, x2, y2 = bbox
    return max(0, x2 - x1) * max(0, y2 - y1)


def _bbox_iou(a, b):
    ax1, ay1, ax2, ay2 = a
    bx1, by1, bx2, by2 = b
    ix1, iy1 = max(ax1, bx1), max(ay1, by1)
    ix2, iy2 = min(ax2, bx2), min(ay2, by2)
    iw, ih = max(0, ix2 - ix1), max(0, iy2 - iy1)
    inter = iw * ih
    area_a = max(0, ax2 - ax1) * max(0, ay2 - ay1)
    area_b = max(0, bx2 - bx1) * max(0, by2 - by1)
    union = area_a + area_b - inter + 1e-6
    return inter / union


def _allowed_class_ids():
    if getattr(config, "DETECT_ALL_NON_PERSON", False):
        return {int(config.PERSON_CLASS)}
    ids = {int(config.PERSON_CLASS)}
    ids.update(int(x) for x in getattr(config, "OBJECT_CLASSES", []))
    return ids


def _centroid_dist(t, d):
    tcx, tcy = t["centroid"]
    dcx, dcy = d["centroid"]
    return math.hypot(tcx - dcx, tcy - dcy)


def _apply_detection_label(track, det):
    track["class_id"] = det["class_id"]
    track["class_name"] = det.get("class_name", config.CLASS_NAMES.get(det["class_id"], "Unknown"))
    track["confidence"] = det["confidence"]


def _sync_track_labels_from_detections(tracks, detections, iou_min):
    """
    Har track ko is frame ki YOLO detection se match karo.
    Pehle global greedy: sab (track, det) pairs ko IoU ke hisaab se sort karke
    best matches lo — isse chhota bag galat bade person-det se chipakne se bachta hai.
    Phir invalid class (-1 / unknown) par centroid fallback.
    """
    if not tracks or not detections:
        return tracks

    allowed = _allowed_class_ids()

    pairs = []
    for ti, t in enumerate(tracks):
        tb = t["bbox"]
        for j, d in enumerate(detections):
            iou = _bbox_iou(tb, d["bbox"])
            if iou > 0.001:
                pairs.append((iou, ti, j))
    pairs.sort(key=lambda x: x[0], reverse=True)

    used_t = set()
    used_d = set()
    for iou, ti, j in pairs:
        if ti in used_t or j in used_d:
            continue
        if iou < iou_min:
            break
        used_t.add(ti)
        used_d.add(j)
        _apply_detection_label(tracks[ti], detections[j])

    max_px = float(getattr(config, "TRACK_SYNC_CENTROID_FALLBACK_PX", 0.0) or 0.0)
    if max_px <= 0:
        return tracks

    for t in tracks:
        if getattr(config, "DETECT_ALL_NON_PERSON", False) and t["class_id"] >= 0:
            continue
        if t["class_id"] in allowed:
            continue
        best = None
        best_d = None
        for d in detections:
            dist = _centroid_dist(t, d)
            if best is None or dist < best:
                best = dist
                best_d = d
        if best_d is not None and best is not None and best <= max_px:
            _apply_detection_label(t, best_d)

    return tracks


class ObjectTracker:
    """
    Deep SORT algorithm se har object ko track karta hai.
    Ek baar detect hone ke baad, object ko unique ID milta hai.
    Yeh ID tab tak same rehta hai jab tak object frame mein hai.
    
    Returns: list of tracked objects with their IDs
    """

    def __init__(self):
        print("[Tracker] Initializing Deep SORT tracker...")
        self.tracker = DeepSort(
            max_age=config.MAX_AGE,
            n_init=config.MIN_HITS,
            max_iou_distance=1.0 - config.IOU_THRESHOLD,
        )
        print("[Tracker] Deep SORT ready.")

    def update(self, detections, frame):
        """
        Detections ko tracker mein feed karo.
        
        Input detections format:
        [ {'bbox': [x1,y1,x2,y2], 'confidence': 0.9, 'class_id': 24, ...}, ...]
        
        Returns: list of tracked objects
        [
            {
                'track_id':   5,
                'class_id':   24,
                'class_name': 'Backpack',
                'confidence': 0.88,
                'bbox':       [x1, y1, x2, y2],
                'centroid':   (cx, cy)
            },
            ...
        ]
        """
        if not detections:
            # Koi detection nahi — phir bhi update karo (tracks expire honge)
            self.tracker.update_tracks([], frame=frame)
            return []

        # Deep SORT format: ([left, top, w, h], confidence, class_id)
        raw_detections = []
        detection_meta = []

        for det in detections:
            x1, y1, x2, y2 = det['bbox']
            w = x2 - x1
            h = y2 - y1
            raw_detections.append(([x1, y1, w, h], det['confidence'], det['class_id']))
            detection_meta.append(det)

        tracks = self.tracker.update_tracks(raw_detections, frame=frame)

        tracked_objects = []
        for track in tracks:
            if not track.is_confirmed():
                continue  # Confirmed tracks hi lo
            if getattr(track, "time_since_update", 0) > 0:
                continue  # Sirf current-frame updated tracks count karo (ghost count avoid)

            track_id = track.track_id
            ltrb     = track.to_ltrb()  # [left, top, right, bottom]
            x1, y1, x2, y2 = map(int, ltrb)
            cx = (x1 + x2) // 2
            cy = (y1 + y2) // 2

            # Class info
            class_id   = int(track.det_class) if track.det_class is not None else -1
            class_name = config.CLASS_NAMES.get(class_id, str(class_id))
            confidence = float(track.det_conf) if track.det_conf is not None else 0.0

            tracked_objects.append({
                'track_id':   track_id,
                'class_id':   class_id,
                'class_name': class_name,
                'confidence': confidence,
                'bbox':       [x1, y1, x2, y2],
                'centroid':   (cx, cy)
            })

        if getattr(config, "TRACK_SYNC_CLASS_FROM_YOLO", True) and detection_meta:
            iou_min = float(getattr(config, "TRACK_LABEL_SYNC_IOU", 0.25))
            _sync_track_labels_from_detections(tracked_objects, detection_meta, iou_min)

        return tracked_objects

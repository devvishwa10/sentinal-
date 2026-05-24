# ============================================
# modules/association.py
# MODULE 5: Person-Object Association
# Kaunsa object kis person ka hai — track karo
# ============================================

import math
import config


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


def _expand_bbox(bbox, ratio, frame_w, frame_h):
    x1, y1, x2, y2 = bbox
    bw, bh = x2 - x1, y2 - y1
    pad_x = int(bw * ratio)
    pad_y = int(bh * ratio)
    return [
        max(0, x1 - pad_x),
        max(0, y1 - pad_y),
        min(frame_w - 1, x2 + pad_x),
        min(frame_h - 1, y2 + pad_y),
    ]


def _bbox_gap_distance(a, b):
    """Axis-aligned boxes ke beech minimum edge distance (0 = overlap)."""
    ax1, ay1, ax2, ay2 = a
    bx1, by1, bx2, by2 = b
    if ax2 < bx1:
        dx = bx1 - ax2
    elif bx2 < ax1:
        dx = ax1 - bx2
    else:
        dx = 0
    if ay2 < by1:
        dy = by1 - ay2
    elif by2 < ay1:
        dy = ay1 - by2
    else:
        dy = 0
    return math.hypot(dx, dy)


class PersonObjectAssociation:
    """
    Har object ke liye check karta hai ki uske paas koi person hai ya nahi.

    Pehle sirf centroid distance tha — bag zameen par ho to galat "door".
    Ab: bbox gap + optional IoU + expanded person bbox.
    """

    def __init__(self):
        self.frame_width = config.FRAME_WIDTH
        self.frame_height = config.FRAME_HEIGHT
        self.distance_ratio = config.ASSOCIATION_DISTANCE_RATIO
        self.distance_threshold = self.distance_ratio * self.frame_width
        self.person_expand = float(getattr(config, "ASSOCIATION_PERSON_EXPAND_RATIO", 0.12))
        self.iou_near = float(getattr(config, "ASSOCIATION_IOU_NEAR", 0.02))
        print(f"[Association] Distance threshold: {self.distance_threshold:.0f}px (bbox-based)")

    def set_frame_size(self, width, height):
        if width > 0 and height > 0:
            self.frame_width = int(width)
            self.frame_height = int(height)
            self.distance_threshold = self.distance_ratio * self.frame_width

    def _person_near_object(self, person, obj):
        pb = person["bbox"]
        ob = obj["bbox"]
        if _bbox_iou(pb, ob) >= self.iou_near:
            return True, 0.0

        expanded = _expand_bbox(
            pb, self.person_expand, self.frame_width, self.frame_height
        )
        gap_dist = _bbox_gap_distance(expanded, ob)

        p_cx, p_cy = person["centroid"]
        o_cx, o_cy = obj["centroid"]
        centroid_dist = math.hypot(o_cx - p_cx, o_cy - p_cy)

        # Bbox gap primary; centroid backup jab boxes bahut chhote hon
        effective_dist = gap_dist if gap_dist > 0 else centroid_dist
        return effective_dist < self.distance_threshold, effective_dist

    def associate(self, persons, objects):
        """
        Persons aur objects ke beech association karo.

        Returns: objects with extra keys:
        - 'owner_near':   True/False
        - 'nearest_dist': nearest person distance (pixels)
        - 'owner_id':     track_id of nearest person (or None)
        """
        for obj in objects:
            nearest_dist = float("inf")
            nearest_owner = None
            owner_near = False

            for person in persons:
                near, dist = self._person_near_object(person, obj)
                if dist < nearest_dist:
                    nearest_dist = dist
                    nearest_owner = person.get("track_id")
                if near:
                    owner_near = True

            obj["owner_near"] = owner_near
            obj["nearest_dist"] = nearest_dist
            obj["owner_id"] = nearest_owner if owner_near else None

        return objects

    def update_threshold(self, new_ratio):
        """Runtime mein threshold change karo"""
        self.distance_ratio = new_ratio
        self.distance_threshold = new_ratio * self.frame_width

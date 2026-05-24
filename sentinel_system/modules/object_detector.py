# ============================================
# modules/object_detector.py
# MODULE 3: Object Detection (YOLOv8)
# Person, Bag, Suitcase, Backpack detect karo
# ============================================

from ultralytics import YOLO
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
    union = area_a + area_b - inter + 1e-6
    return inter / union


class ObjectDetector:
    """
    YOLOv8 model use karke objects detect karta hai.
    
    Returns list of detections:
    [
        {
            'class_id':   0,
            'class_name': 'Person',
            'confidence': 0.91,
            'bbox':       [x1, y1, x2, y2],   # pixels
            'centroid':   (cx, cy)
        },
        ...
    ]
    """

    def __init__(self):
        print(f"[Detector] Loading YOLOv8 model: {config.YOLO_MODEL} ...")
        self.model = YOLO(config.YOLO_MODEL)
        # Ultralytics model ke native class names (COCO for yolov8*.pt)
        self.model_class_names = dict(getattr(self.model, "names", {}) or {})
        # Fuse conv/bn for a bit more inference speed (safe no-op if not supported).
        try:
            self.model.fuse()
        except Exception:
            pass
        try:
            from utils.risk_filter import get_high_risk_class_names
        except ModuleNotFoundError:
            from sentinel_system.utils.risk_filter import get_high_risk_class_names
        print(f"[Detector] Model loaded: {config.YOLO_MODEL}")
        if getattr(config, "DETECT_ALL_NON_PERSON", False):
            print("[Detector] Detect: ALL non-person objects")
        if getattr(config, "RISK_FILTER_ENABLED", True):
            print(f"[Detector] Risk filter — unattended only: {get_high_risk_class_names(self.model_class_names)}")

    def detect(self, frame):
        """
        Ek frame pe detection run karo.
        Returns: list of detection dicts
        """
        max_det = getattr(config, "MAX_DETECTIONS", 300)
        imgsz = getattr(config, "YOLO_IMGSZ", 640)
        nms_iou = getattr(config, "YOLO_NMS_IOU", 0.7)

        def parse_results(results):
            out = []
            for result in results:
                for box in result.boxes:
                    class_id = int(box.cls[0])
                    confidence = float(box.conf[0])
                    x1, y1, x2, y2 = map(int, box.xyxy[0])
                    cx = (x1 + x2) // 2
                    cy = (y1 + y2) // 2
                    out.append(
                        {
                            "class_id": class_id,
                            # Priority: model-native COCO name > config override > Unknown
                            "class_name": self.model_class_names.get(
                                class_id, config.CLASS_NAMES.get(class_id, "Unknown")
                            ),
                            "confidence": confidence,
                            "bbox": [x1, y1, x2, y2],
                            "centroid": (cx, cy),
                        }
                    )
            return out

        person_id = int(config.PERSON_CLASS)
        object_classes = [int(x) for x in getattr(config, "OBJECT_CLASSES", [])]
        person_min_area = int(getattr(config, "PERSON_MIN_AREA_PX", 0) or 0)

        def filter_persons(person_dets):
            if person_min_area <= 0:
                return person_dets
            filtered = []
            for p in person_dets:
                x1, y1, x2, y2 = p["bbox"]
                if (x2 - x1) * (y2 - y1) >= person_min_area:
                    filtered.append(p)
            return filtered

        if getattr(config, "DETECT_ALL_NON_PERSON", False):
            # Person ko strict threshold par detect karo, baki classes ko object threshold par.
            person_results = self.model.predict(
                source=frame,
                conf=getattr(config, "PERSON_CONFIDENCE", getattr(config, "DETECTION_CONFIDENCE", 0.25)),
                iou=nms_iou,
                classes=[person_id],
                imgsz=imgsz,
                max_det=max_det,
                verbose=False,
                stream=False,
            )
            all_results = self.model.predict(
                source=frame,
                conf=getattr(config, "OBJECT_CONFIDENCE", getattr(config, "DETECTION_CONFIDENCE", 0.25)),
                iou=nms_iou,
                classes=None,
                imgsz=imgsz,
                max_det=max_det,
                verbose=False,
                stream=False,
            )
            person_dets = filter_persons(parse_results(person_results))
            object_dets = [d for d in parse_results(all_results) if d["class_id"] != person_id]
            return person_dets + object_dets

        # Dual-pass detection: person ke liye strict threshold, objects ke liye sensitive threshold.
        person_results = self.model.predict(
            source=frame,
            conf=getattr(config, "PERSON_CONFIDENCE", getattr(config, "DETECTION_CONFIDENCE", 0.25)),
            iou=nms_iou,
            classes=[person_id],
            imgsz=imgsz,
            max_det=max_det,
            verbose=False,
            stream=False,
        )
        object_results = self.model.predict(
            source=frame,
            conf=getattr(config, "OBJECT_CONFIDENCE", getattr(config, "DETECTION_CONFIDENCE", 0.25)),
            iou=nms_iou,
            classes=object_classes,
            imgsz=imgsz,
            max_det=max_det,
            verbose=False,
            stream=False,
        )

        person_dets = filter_persons(parse_results(person_results))
        object_dets = parse_results(object_results)

        # Conflict resolver: heavy overlap + similar confidence => object ko prefer karo.
        conflict_iou = float(getattr(config, "PERSON_OBJECT_CONFLICT_IOU", 0.58))
        margin = float(getattr(config, "PERSON_SUPPRESS_MARGIN", 0.10))
        filtered_persons = []
        for p in person_dets:
            suppress = False
            for o in object_dets:
                if _bbox_iou(p["bbox"], o["bbox"]) >= conflict_iou:
                    if p["confidence"] <= o["confidence"] + margin:
                        suppress = True
                        break
            if not suppress:
                filtered_persons.append(p)

        return filtered_persons + object_dets

    def split_detections(self, detections):
        """
        Detections ko 2 groups mein split karo:
        - persons: class_id == 0
        - objects: (config ke hisaab se) non-person ya selected classes
        """
        persons = [d for d in detections if d["class_id"] == config.PERSON_CLASS]

        if getattr(config, "DETECT_ALL_NON_PERSON", False):
            objects = [d for d in detections if d["class_id"] != config.PERSON_CLASS]
        else:
            objects = [d for d in detections if d["class_id"] in config.OBJECT_CLASSES]
        return persons, objects

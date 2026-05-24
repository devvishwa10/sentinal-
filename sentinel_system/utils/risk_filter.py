# ============================================
# utils/risk_filter.py
# Detect sab objects; unattended sirf high-risk par
# ============================================

import config

# COCO IDs — chhodi / desk items = harmless (detect only)
# 24=backpack, 26=handbag, 28=suitcase = high risk (unattended eligible)
DEFAULT_HIGH_RISK_CLASS_IDS = (24, 26, 28)


def risk_filter_enabled():
    if hasattr(config, "RISK_FILTER_ENABLED"):
        return bool(config.RISK_FILTER_ENABLED)
    return bool(getattr(config, "UNATTENDED_MONITOR_ONLY", True))


def get_high_risk_class_ids():
    ids = getattr(config, "HIGH_RISK_CLASS_IDS", None)
    if ids is None:
        ids = getattr(config, "OBJECT_CLASSES", None)
    if ids:
        return {int(x) for x in ids}
    return set(DEFAULT_HIGH_RISK_CLASS_IDS)


def is_high_risk(obj):
    """Unattended timer / alert is object par chalega."""
    if not risk_filter_enabled():
        return True
    return int(obj.get("class_id", -1)) in get_high_risk_class_ids()


def is_harmless(obj):
    """Detect hoga, par unattended nahi."""
    return not is_high_risk(obj)


def tag_risk_level(obj):
    obj["risk_level"] = "high" if is_high_risk(obj) else "harmless"
    return obj


def split_by_risk(objects):
    """
    Returns: (high_risk_list, harmless_list)
    Har object par risk_level set hota hai.
    """
    high_risk = []
    harmless = []
    for obj in objects:
        tag_risk_level(obj)
        if is_high_risk(obj):
            high_risk.append(obj)
        else:
            harmless.append(obj)
    return high_risk, harmless


def get_high_risk_class_names(model_names=None):
    ids = sorted(get_high_risk_class_ids())
    names = model_names or {}
    return [names.get(cid, str(cid)) for cid in ids]

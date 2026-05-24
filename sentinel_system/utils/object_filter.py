# Backward-compatible wrapper — use utils.risk_filter for new code
try:
    from utils.risk_filter import (
        get_high_risk_class_ids as get_monitor_class_ids,
        get_high_risk_class_names as get_monitor_class_names,
        is_high_risk as is_monitored_object,
        split_by_risk,
    )
except ModuleNotFoundError:
    from sentinel_system.utils.risk_filter import (
        get_high_risk_class_ids as get_monitor_class_ids,
        get_high_risk_class_names as get_monitor_class_names,
        is_high_risk as is_monitored_object,
        split_by_risk,
    )

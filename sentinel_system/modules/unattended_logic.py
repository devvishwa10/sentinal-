# ============================================
# modules/unattended_logic.py
# MODULE 6: Unattended Object Decision Logic
# Timer-based: Agar object X seconds tak akela raha → ALERT
# ============================================

import time
import config

class UnattendedLogic:
    """
    Har tracked object ka timer manage karta hai.
    
    State machine:
    - ATTENDED   → owner paas hai, timer = 0
    - TIMING     → owner door gaya, timer chal raha
    - UNATTENDED → timer threshold cross kar gaya → ALERT!
    - CLEARED    → owner wapas aaya
    """

    def __init__(self, use_video_timeline=False):
        # Dictionary: track_id → timer info
        # { track_id: { 'start_time': float, 'elapsed': float, 'status': str, 'alerted': bool } }
        self.timers = {}
        self.threshold = config.UNATTENDED_THRESHOLD_SECONDS
        self.grace = float(getattr(config, "OWNER_ABSENCE_GRACE_SECONDS", 0.0) or 0.0)
        self.use_video_timeline = use_video_timeline
        mode = "video timeline" if use_video_timeline else "wall-clock"
        grace_msg = f", grace={self.grace}s" if self.grace > 0 else ""
        print(f"[UnattendedLogic] Timer threshold: {self.threshold}s ({mode}{grace_msg})")

    def update(self, objects, timeline_seconds=None):
        """
        Sab objects ke timers update karo.
        
        Returns: objects with extra fields:
        - 'elapsed_time': float (seconds owner door)
        - 'status':       'ATTENDED' | 'TIMING' | 'UNATTENDED'
        - 'is_new_alert': True agar abhi alert hua (ek baar hi True hoga)
        """
        if self.use_video_timeline and timeline_seconds is not None:
            current_time = float(timeline_seconds)
        else:
            current_time = time.time()
        active_ids   = set()

        for obj in objects:
            tid = obj['track_id']
            active_ids.add(tid)

            if tid not in self.timers:
                # Naya object — initialize karo
                self.timers[tid] = {
                    'start_time': None,
                    'owner_gone_since': None,
                    'elapsed':    0.0,
                    'status':     'ATTENDED',
                    'alerted':    False,
                }

            timer = self.timers[tid]
            owner_near = obj.get('owner_near', True)

            if owner_near:
                # Owner paas hai — timer reset
                timer['start_time'] = None
                timer['owner_gone_since'] = None
                timer['elapsed']    = 0.0
                timer['status']     = 'ATTENDED'
                timer['alerted']    = False
            else:
                if timer['owner_gone_since'] is None:
                    timer['owner_gone_since'] = current_time

                gone_for = current_time - timer['owner_gone_since']
                if gone_for < self.grace:
                    timer['start_time'] = None
                    timer['elapsed'] = 0.0
                    timer['status'] = 'ATTENDED'
                    obj['is_new_alert'] = False
                else:
                    if timer['start_time'] is None:
                        timer['start_time'] = timer['owner_gone_since'] + self.grace

                    timer['elapsed'] = current_time - timer['start_time']

                    if timer['elapsed'] >= self.threshold:
                        was_alerted = timer['alerted']
                        timer['status']  = 'UNATTENDED'
                        timer['alerted'] = True
                        obj['is_new_alert'] = not was_alerted
                    else:
                        timer['status']     = 'TIMING'
                        obj['is_new_alert'] = False

            # Object ko timer info attach karo
            obj['elapsed_time'] = timer['elapsed']
            obj['status']       = timer['status']
            obj.setdefault('is_new_alert', False)

        # Purane tracks clean karo jo ab frame mein nahi hain
        stale_ids = set(self.timers.keys()) - active_ids
        for tid in stale_ids:
            del self.timers[tid]

        return objects

    def get_timer_percent(self, track_id):
        """0.0 to 1.0 — kitna timer bhar gaya"""
        if track_id not in self.timers:
            return 0.0
        elapsed = self.timers[track_id]['elapsed']
        return min(elapsed / self.threshold, 1.0)

    def set_threshold(self, seconds):
        """Threshold change karo (runtime mein)"""
        self.threshold = seconds
        print(f"[UnattendedLogic] Threshold updated to {seconds}s")

# ============================================
# modules/alert_system.py
# MODULE 7: Alert System
# Sound + Snapshot + Gmail (photo attachment)
# ============================================

import cv2
import os
import time
import threading
import datetime
import config


class AlertSystem:
    """
    Unattended object detect hone par alerts:
    1. Sound beep
    2. Snapshot save
    3. Gmail with alert photo (optional)
    """

    def __init__(self):
        self.last_alert_times = {}
        self.cooldown = config.ALERT_COOLDOWN_SECONDS
        self._email_warned = False
        print("[AlertSystem] Alert system initialized.")
        print(
            f"[AlertSystem] Sound={config.ENABLE_SOUND_ALERT}, "
            f"Snapshot={config.ENABLE_SNAPSHOT}, "
            f"Email={config.ENABLE_EMAIL_ALERT}"
        )
        if config.ENABLE_EMAIL_ALERT and not self._is_email_ready():
            print(
                "[AlertSystem] Email ON hai lekin config incomplete. "
                "config.py me Gmail + App Password set karo (email_setup.txt dekho)."
            )

    def _is_email_ready(self):
        sender = getattr(config, "EMAIL_SENDER", "")
        password = getattr(config, "EMAIL_PASSWORD", "")
        receiver = getattr(config, "EMAIL_RECEIVER", "")
        placeholders = {"youremail@gmail.com", "yourapppassword", "security@example.com"}
        return (
            sender and password and receiver
            and sender not in placeholders
            and password not in placeholders
            and receiver not in placeholders
        )

    def trigger(self, obj, frame):
        tid = obj["track_id"]
        now = time.time()

        if tid in self.last_alert_times:
            if now - self.last_alert_times[tid] < self.cooldown:
                return

        self.last_alert_times[tid] = now

        obj_name = obj["class_name"]
        track_id = obj["track_id"]
        elapsed = obj.get("elapsed_time", 0)

        print(f"\n{'=' * 55}")
        print(f"  ALERT: UNATTENDED {obj_name.upper()} DETECTED!")
        print(f"  Track ID : {track_id}")
        print(f"  Duration : {elapsed:.1f} seconds unattended")
        print(f"  Location : {obj['centroid']}")
        print(f"  Time     : {datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        print(f"{'=' * 55}\n")

        if config.ENABLE_SOUND_ALERT:
            threading.Thread(target=self._play_beep, daemon=True).start()

        alert_image = None
        if frame is not None and (
            config.ENABLE_SNAPSHOT or config.ENABLE_EMAIL_ALERT
        ):
            alert_image = self._build_alert_image(frame, obj)

        if config.ENABLE_SNAPSHOT and alert_image is not None:
            threading.Thread(
                target=self._save_snapshot_image,
                args=(alert_image, obj),
                daemon=True,
            ).start()

        if config.ENABLE_EMAIL_ALERT:
            threading.Thread(
                target=self._send_email,
                args=(obj, alert_image),
                daemon=True,
            ).start()

    def _build_alert_image(self, frame, obj):
        snap = frame.copy()
        x1, y1, x2, y2 = obj["bbox"]
        cv2.rectangle(snap, (x1, y1), (x2, y2), (0, 0, 255), 3)
        cv2.putText(
            snap,
            f"ALERT: {obj['class_name']}",
            (x1, max(25, y1 - 10)),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.7,
            (0, 0, 255),
            2,
        )
        return snap

    def _play_beep(self):
        try:
            import pygame
            import numpy as np

            pygame.mixer.init(frequency=44100, size=-16, channels=1, buffer=512)
            for _ in range(3):
                sample_rate = 44100
                duration = 0.2
                t = np.linspace(0, duration, int(sample_rate * duration), False)
                wave = (np.sin(2 * np.pi * 880 * t) * 32767).astype(np.int16)
                sound = pygame.sndarray.make_sound(
                    wave.reshape(-1, 1).repeat(2, axis=1)
                )
                sound.play()
                time.sleep(0.35)
        except Exception:
            try:
                print("\a")
            except Exception:
                pass

    def _save_snapshot_image(self, snap, obj):
        try:
            timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"alert_OBJ{obj['track_id']}_{obj['class_name']}_{timestamp}.jpg"
            filepath = os.path.join(config.SNAPSHOT_DIR, filename)
            cv2.imwrite(filepath, snap)
            print(f"[AlertSystem] Snapshot saved: {filepath}")
        except Exception as e:
            print(f"[AlertSystem] Snapshot error: {e}")

    def _send_email(self, obj, alert_image):
        if not self._is_email_ready():
            if not self._email_warned:
                print(
                    "[AlertSystem] Email skip: config.py me EMAIL_SENDER, "
                    "EMAIL_PASSWORD (App Password), EMAIL_RECEIVER set karo."
                )
                self._email_warned = True
            return

        try:
            import smtplib
            from email.mime.text import MIMEText
            from email.mime.multipart import MIMEMultipart
            from email.mime.image import MIMEImage

            obj_name = obj.get("class_name", "Unknown")
            track_id = obj.get("track_id", "?")
            elapsed = obj.get("elapsed_time", 0)
            centroid = obj.get("centroid", (0, 0))
            ts = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

            msg = MIMEMultipart()
            msg["From"] = config.EMAIL_SENDER
            msg["To"] = config.EMAIL_RECEIVER
            msg["Subject"] = f"SENTINEL ALERT: Unattended {obj_name} detected"

            body = f"""SENTINEL - Unattended Object Detection
========================================

ALERT TYPE : Unattended Object
OBJECT     : {obj_name}
TRACK ID   : {track_id}
DURATION   : {elapsed:.1f} seconds
LOCATION   : {centroid}
TIMESTAMP  : {ts}

Photo attached with this email.
Immediate action required.
"""
            msg.attach(MIMEText(body, "plain"))

            if alert_image is not None:
                ok, buf = cv2.imencode(".jpg", alert_image)
                if ok:
                    img_name = (
                        f"alert_OBJ{track_id}_{obj_name}_"
                        f"{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}.jpg"
                    )
                    img_part = MIMEImage(buf.tobytes(), _subtype="jpeg")
                    img_part.add_header(
                        "Content-Disposition", "attachment", filename=img_name
                    )
                    msg.attach(img_part)
                else:
                    print("[AlertSystem] Email: photo encode fail, text-only bheja.")
            else:
                print("[AlertSystem] Email: frame missing, text-only bheja.")

            with smtplib.SMTP(config.SMTP_SERVER, config.SMTP_PORT, timeout=30) as server:
                server.ehlo()
                server.starttls()
                server.ehlo()
                server.login(config.EMAIL_SENDER, config.EMAIL_PASSWORD)
                server.send_message(msg)

            print(f"[AlertSystem] Email + photo sent to {config.EMAIL_RECEIVER}")
        except smtplib.SMTPAuthenticationError:
            print(
                "[AlertSystem] Gmail login fail. App Password use karo "
                "(normal password nahi). email_setup.txt dekho."
            )
        except Exception as e:
            print(f"[AlertSystem] Email error: {e}")

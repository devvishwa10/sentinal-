# ============================================
# modules/video_input.py
# MODULE 1: Video Input
# Webcam ya video file se frames lena
# ============================================

import cv2
import sys
import os
import config

class VideoInput:
    """
    Camera ya video file open karta hai aur frames deta hai.
    
    Usage:
        vid = VideoInput()
        vid.open()
        while True:
            ret, frame = vid.read()
            if not ret:
                break
        vid.release()
    """

    def __init__(self, source=None):
        # Agar source nahi diya to config se lo
        self.source = source if source is not None else config.CAMERA_SOURCE
        self.cap = None
        self.fps = config.TARGET_FPS

    def _resolve_file_source(self, source):
        """Relative path ko resolve karo (cwd = sentinel_system)."""
        if os.path.isabs(source) and os.path.isfile(source):
            return source

        candidates = [
            os.path.abspath(source),
            os.path.abspath(os.path.join("..", source)),
        ]
        for path in candidates:
            if os.path.isfile(path):
                return path
        return source

    def open(self):
        """Camera/video open karo"""
        open_source = self.source
        if isinstance(self.source, str):
            open_source = self._resolve_file_source(self.source)
            if open_source != self.source:
                print(f"[VideoInput] Resolved path: {open_source}")

        print(f"[VideoInput] Opening source: {open_source}")
        self.cap = cv2.VideoCapture(open_source)
        if isinstance(self.source, str) and self.cap.isOpened():
            self.source = open_source

        if not self.cap.isOpened():
            print(f"[ERROR] Camera/Video source open nahi hua: {self.source}")
            sys.exit(1)

        # Webcam ke liye resolution set karo
        if isinstance(self.source, int):
            self.cap.set(cv2.CAP_PROP_FRAME_WIDTH,  config.FRAME_WIDTH)
            self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, config.FRAME_HEIGHT)
            self.cap.set(cv2.CAP_PROP_FPS, config.TARGET_FPS)
            print(f"[VideoInput] Webcam opened — {config.FRAME_WIDTH}x{config.FRAME_HEIGHT} @ {config.TARGET_FPS}fps")
        else:
            # Video file
            total_frames = int(self.cap.get(cv2.CAP_PROP_FRAME_COUNT))
            video_fps    = self.cap.get(cv2.CAP_PROP_FPS)
            print(f"[VideoInput] Video file opened — {total_frames} frames @ {video_fps:.1f}fps")

    def read(self):
        """
        Ek frame read karo.
        Returns: (success: bool, frame: np.ndarray)
        """
        if self.cap is None:
            raise RuntimeError("VideoInput.open() pehle call karo!")
        ret, frame = self.cap.read()
        return ret, frame

    def get_fps(self):
        """Actual FPS return karo"""
        return self.cap.get(cv2.CAP_PROP_FPS) if self.cap else config.TARGET_FPS

    def get_frame_count(self):
        """Video file ki total frames (webcam par 0)."""
        if self.cap and isinstance(self.source, str):
            return int(self.cap.get(cv2.CAP_PROP_FRAME_COUNT))
        return 0

    def release(self):
        """Resources free karo"""
        if self.cap:
            self.cap.release()
            print("[VideoInput] Camera released.")

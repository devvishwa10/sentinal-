# ============================================
# modules/frame_processor.py
# MODULE 2: Frame Processing
# Resize, denoise, normalize frames
# ============================================

import cv2
import config

class FrameProcessor:
    """
    Raw frame ko process karke YOLO ke liye ready karta hai.
    
    Kya karta hai:
    - Frame resize karta hai (faster processing)
    - Optional: Gaussian blur (noise remove)
    - FPS throttle support
    """

    def __init__(self):
        self.target_w = config.FRAME_WIDTH
        self.target_h = config.FRAME_HEIGHT

    def process(self, frame):
        """
        Frame ko resize aur clean karo.
        Returns: processed frame (np.ndarray)
        """
        if frame is None:
            return None

        # Step 1: Optional resize (speed vs accuracy trade-off)
        if getattr(config, "RESIZE_FRAME_FOR_YOLO", True):
            h, w = frame.shape[:2]
            if w != self.target_w or h != self.target_h:
                frame = cv2.resize(
                    frame,
                    (self.target_w, self.target_h),
                    interpolation=cv2.INTER_LINEAR if (w > self.target_w and h > self.target_h) else cv2.INTER_AREA,
                )

        # Step 2: Optional blur for noise removal (helps YOLO for CCTV)
        if getattr(config, "APPLY_GAUSSIAN_BLUR", False):
            k = int(getattr(config, "GAUSSIAN_BLUR_KERNEL", 3))
            if k % 2 == 0:
                k += 1  # GaussianBlur kernel should be odd
            frame = cv2.GaussianBlur(frame, (k, k), 0)

        return frame

    def flip_horizontal(self, frame):
        """
        Webcam mirror effect hata do (agar camera flipped hai)
        """
        return cv2.flip(frame, 1)

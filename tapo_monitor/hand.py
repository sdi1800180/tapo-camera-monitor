"""MediaPipe palm detection on a BGR camera frame using the OpenCV Zoo ONNX model."""
from pathlib import Path

import numpy as np

from tapo_monitor.motion import cv2


class HandDetector:
    min_score = 0.70
    input_size = 192

    def __init__(self):
        model = Path(__file__).with_name('models') / 'palm_detection_mediapipe_2023feb.onnx'
        self.net = cv2.dnn.readNetFromONNX(str(model))

    def best_score(self, frame):
        height, width = frame.shape[:2]
        scale = self.input_size / max(height, width)
        w, h = max(1, round(width * scale)), max(1, round(height * scale))
        left, top = (self.input_size - w) // 2, (self.input_size - h) // 2
        image = np.zeros((self.input_size, self.input_size, 3), dtype=np.uint8)
        image[top:top+h, left:left+w] = cv2.resize(frame, (w, h))
        rgb = cv2.cvtColor(image, cv2.COLOR_BGR2RGB).astype(np.float32) / 255
        self.net.setInput(rgb[None])

        # The score head has one logit per palm candidate. Only presence is needed.
        logits = self.net.forward('Identity_1')
        return float(1 / (1 + np.exp(-np.clip(float(logits.max()), -80, 80))))


def motion_crop(frame, center):
    """Keep local palm detail when the full camera view is resized to 192 px."""
    height, width = frame.shape[:2]
    side = max(1, round(0.8 * min(width, height)))
    x = min(max(0, round(center[0] * width - side / 2)), width - side)
    y = min(max(0, round(center[1] * height - side / 2)), height - side)
    return frame[y:y+side, x:x+side]

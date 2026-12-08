"""Consecutive-frame motion detection, not AI or person recognition."""
import os
os.environ.setdefault('OPENCV_LOG_LEVEL','SILENT')
os.environ.setdefault('OPENCV_FFMPEG_LOGLEVEL','-8')
import cv2
import numpy as np


class MotionDetector:
    def __init__(self, threshold=.02, cooldown=10, warmup=10):
        self.threshold,self.cooldown,self.warmup = threshold,cooldown,warmup
        self.previous = None
        self.center = None
        self.frames = 0
        self.last_event = float('-inf')

    def observe(self, frame: np.ndarray, now: float):
        resized = cv2.resize(frame,(640,360))
        gray = cv2.GaussianBlur(cv2.cvtColor(resized,cv2.COLOR_BGR2GRAY),(9,9),0)
        self.frames += 1
        previous,self.previous = self.previous,gray
        if previous is None or self.frames <= self.warmup:
            return None
        mask = cv2.threshold(cv2.absdiff(gray,previous),25,255,cv2.THRESH_BINARY)[1]
        mask = cv2.morphologyEx(mask,cv2.MORPH_OPEN,np.ones((3,3),np.uint8))
        ratio = float(np.count_nonzero(mask)/mask.size)
        if ratio >= self.threshold and now-self.last_event >= self.cooldown:
            moments = cv2.moments(mask, binaryImage=True)
            self.center = (moments['m10'] / moments['m00'] / mask.shape[1],
                           moments['m01'] / moments['m00'] / mask.shape[0])
            self.last_event = now
            return ratio
        return None

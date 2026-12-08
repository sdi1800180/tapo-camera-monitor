"""Local person detection on a short sample of frames from each motion event."""
from concurrent.futures import ThreadPoolExecutor
import logging

import numpy as np

from tapo_monitor.hand import HandDetector, motion_crop


class PersonDetector:
    def __init__(self):
        import torch
        from torchvision.models.detection import (
            SSDLite320_MobileNet_V3_Large_Weights, ssdlite320_mobilenet_v3_large,
        )

        torch.set_num_threads(2)
        weights = SSDLite320_MobileNet_V3_Large_Weights.COCO_V1
        self.model = ssdlite320_mobilenet_v3_large(weights=weights).eval()
        self.transform = weights.transforms()
        self.person_label = weights.meta['categories'].index('person')

    def best_score(self, frame):
        import torch

        # OpenCV supplies BGR. Torchvision expects RGB, channels first.
        rgb = np.ascontiguousarray(frame[:, :, ::-1])
        with torch.inference_mode():
            image = self.transform(torch.from_numpy(rgb).permute(2, 0, 1))
            prediction = self.model([image])[0]
            scores = prediction['scores'][prediction['labels'] == self.person_label]
            return float(scores.max()) if scores.numel() else 0.0


class MotionPersonChecks:
    """Collect at most three frames per event and run inference off the capture thread."""

    def __init__(self, store, min_score, detector_factory=PersonDetector, hand_factory=HandDetector):
        self.store = store
        self.min_score = min_score
        self.detector_factory = detector_factory
        self.detector = None
        self.hand_factory = hand_factory
        self.hand_detector = None
        self.executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix='person-check')
        self.pending = None

        self.frames = []
        self.event_id = None
        self.center = None
        self.started_at = 0.0

    def start_event(self, event_id, frame, now, center=None):
        self.finish_event()
        if self.pending is not None and not self.pending.done():
            return
        self.event_id = event_id
        self.center = center
        self.started_at = now
        self.frames = [frame.copy()]

    def sample(self, frame, now):
        if not self.frames:
            return
        elapsed = now - self.started_at
        if elapsed > 1.0:
            self.finish_event()
        elif elapsed >= 0.3 * len(self.frames):
            self.frames.append(frame.copy())
            if len(self.frames) == 3:
                self.finish_event()

    def finish_event(self):
        if self.frames:
            self.pending = self.executor.submit(self._check, self.event_id, self.frames, self.center)
            self.frames = []

    def _check(self, event_id, frames, center):
        try:
            if self.detector is None:
                self.detector = self.detector_factory()
            score = max(self.detector.best_score(frame) for frame in frames)
            detected = score >= self.min_score
            hand_score = None if detected else self._check_hand(event_id, frames, center)
            self.store.save_person_check(
                event_id, detected, score, hand_score=hand_score,
                hand_detected=None if hand_score is None else hand_score >= HandDetector.min_score,
            )
        except Exception as error:
            # The motion event already exists. Leave its person check unknown.
            logging.getLogger(__name__).error('Person check for event %s failed (%s)',
                                              event_id, type(error).__name__)

    def _check_hand(self, event_id, frames, center):
        try:
            if self.hand_detector is None:
                self.hand_detector = self.hand_factory()
            best = 0.0
            for frame in frames:
                best = max(best, self.hand_detector.best_score(frame))
                if center is not None and best < HandDetector.min_score:
                    best = max(best, self.hand_detector.best_score(motion_crop(frame, center)))
                if best >= HandDetector.min_score:
                    break
            return best
        except Exception as error:
            logging.getLogger(__name__).error('Hand check for event %s failed (%s)',
                                              event_id, type(error).__name__)
            return None

    def close(self):
        self.finish_event()
        self.executor.shutdown(wait=True)

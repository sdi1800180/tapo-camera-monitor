"""One camera connection; shared in-memory preview, no frame recordings."""
from datetime import datetime, timezone
from threading import Event, Lock, Thread
import logging
import time

from tapo_monitor.cli import open_camera
from tapo_monitor.motion import MotionDetector, cv2
from tapo_monitor.store import EventStore
from tapo_monitor.person import MotionPersonChecks


class CameraWorker:
    def __init__(self,settings):
        self.settings=settings
        self.stop_event=Event()
        self.lock=Lock()
        self.thread=None
        self.jpeg=None
        self.state=dict(connection='connecting',last_frame_at=None,width=None,height=None,
                        last_motion_at=None,started_at=datetime.now(timezone.utc).isoformat())

    def start(self):
        self.thread=Thread(target=self._run,name='tapo-camera',daemon=True)
        self.thread.start()

    def stop(self):
        self.stop_event.set()
        if self.thread is not None:
            self.thread.join(timeout=12)
        with self.lock:
            self.jpeg=None
            self.state['connection']='stopped'

    def status(self):
        with self.lock:
            return dict(self.state)

    def frame(self):
        with self.lock:
            return self.jpeg if self.state['connection']=='connected' else None

    def _run(self):
        store=EventStore(self.settings.database)
        checks = MotionPersonChecks(store, self.settings.person_min_score) if self.settings.person_detection else None
        capture=None
        try:
            while not self.stop_event.is_set():
                try:
                    with self.lock:
                        self.state['connection']='connecting'
                    capture=open_camera(self.settings)
                    success,frame=capture.read() if capture.isOpened() else (False,None)
                    if not success:
                        store.record('connection_unavailable')
                        with self.lock:
                            self.state['connection']='unavailable'
                            self.jpeg=None
                        capture.release()
                        self.stop_event.wait(5)
                        continue
                    store.record('connected')
                    detector=MotionDetector(self.settings.threshold,self.settings.cooldown)
                    last_encode=float('-inf')
                    while success and not self.stop_event.is_set():
                        now=time.monotonic()
                        timestamp=datetime.now(timezone.utc).isoformat()
                        ratio=detector.observe(frame,now)
                        if ratio is not None:
                            event=store.record('motion',ratio)
                            if checks is not None:
                                checks.start_event(event['id'], frame, now, detector.center)
                            with self.lock:
                                self.state['last_motion_at']=event['received_at']
                        elif checks is not None:
                            checks.sample(frame, now)
                        jpeg=None
                        if now-last_encode >= .2:
                            width=min(960,frame.shape[1])
                            preview=cv2.resize(frame,(width,round(frame.shape[0]*width/frame.shape[1])))
                            encoded,buffer=cv2.imencode('.jpg',preview,[cv2.IMWRITE_JPEG_QUALITY,75])
                            if encoded:
                                jpeg=buffer.tobytes()
                            last_encode=now
                        with self.lock:
                            self.state.update(connection='connected',last_frame_at=timestamp,
                                              width=frame.shape[1],height=frame.shape[0])
                            if jpeg is not None:
                                self.jpeg=jpeg
                        success,frame=capture.read()
                    if not self.stop_event.is_set():
                        store.record('connection_lost')
                except Exception as error:
                    # Do not log RTSP URLs or exception messages that could contain credentials.
                    logging.getLogger(__name__).error('Camera worker failure (%s)',type(error).__name__)
                    try:
                        store.record('worker_error')
                    except Exception as store_error:
                        logging.getLogger(__name__).error('Event storage unavailable (%s)', type(store_error).__name__)
                finally:
                    if checks is not None:
                        checks.finish_event()
                    if capture is not None:
                        capture.release()
                        capture=None
                    with self.lock:
                        self.jpeg=None
                        self.state['connection']='unavailable'
                self.stop_event.wait(5)
        finally:
            if capture is not None:
                capture.release()
            if checks is not None:
                checks.close()
            store.close()

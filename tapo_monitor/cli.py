"""Probe a Tapo stream or record local motion events without saving video."""
import argparse
import json
import time

from tapo_monitor.config import Settings
from tapo_monitor.motion import MotionDetector, cv2
from tapo_monitor.store import EventStore
from tapo_monitor.person import MotionPersonChecks


def emit(event):
    print(json.dumps(event),flush=True)


def open_camera(settings):
    # Environment-based log suppression is already set before importing OpenCV.
    # Some OpenCV distributions do not expose this optional Python helper.
    if hasattr(cv2, 'setLogLevel'):
        cv2.setLogLevel(0)
    return cv2.VideoCapture(settings.rtsp_url(),cv2.CAP_FFMPEG,[
        cv2.CAP_PROP_OPEN_TIMEOUT_MSEC,5000,cv2.CAP_PROP_READ_TIMEOUT_MSEC,5000])


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command',choices=['probe','run','demo'])
    args=parser.parse_args(argv)
    if args.command=='demo':
        import numpy as np
        detector=MotionDetector(cooldown=0)
        for index in range(20):
            frame=np.zeros((360,640,3),dtype=np.uint8)
            if index>10:
                left=20+(index%2)*180
                frame[80:220,left:left+120]=255
            ratio=detector.observe(frame,index)
            if ratio is not None:
                emit(dict(kind='demo_motion',motion_ratio=ratio))
        return 0
    try:
        settings=Settings.from_env()
    except ValueError:
        parser.error('Invalid camera configuration. Check CAMERA_HOST, credentials, stream, port and motion settings in .env.')
    store=EventStore(settings.database) if args.command=='run' else None
    checks = MotionPersonChecks(store, settings.person_min_score) if store and settings.person_detection else None
    capture=None
    try:
        while True:
            capture=open_camera(settings)
            success,frame=capture.read() if capture.isOpened() else (False,None)
            if args.command=='probe':
                if not success:
                    print('Could not read the camera. Check the local IP, Camera Account and network access.')
                    return 1
                emit(dict(kind='connection_ok',width=int(frame.shape[1]),height=int(frame.shape[0]),stream=settings.stream))
                return 0
            if not success:
                capture.release()
                emit(store.record('connection_unavailable'))
                time.sleep(5)
                continue
            emit(store.record('connected'))
            detector=MotionDetector(settings.threshold,settings.cooldown)
            while success:
                now = time.monotonic()
                ratio=detector.observe(frame,now)
                if ratio is not None:
                    event = store.record('motion',ratio)
                    emit(event)
                    if checks is not None:
                        checks.start_event(event['id'], frame, now, detector.center)
                elif checks is not None:
                    checks.sample(frame, now)
                success,frame=capture.read()
            if checks is not None:
                checks.finish_event()
            emit(store.record('connection_lost'))
            capture.release()
            time.sleep(5)
    except KeyboardInterrupt:
        print('Camera monitor stopped.')
        return 0
    finally:
        if capture is not None:
            capture.release()
        if checks is not None:
            checks.close()
        if store is not None:
            store.close()


if __name__=='__main__':
    raise SystemExit(main())

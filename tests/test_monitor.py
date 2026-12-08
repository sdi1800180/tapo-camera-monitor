import sqlite3

import numpy as np
import pytest
from tapo_monitor.config import Settings
from tapo_monitor.motion import MotionDetector
from tapo_monitor.store import EventStore


def test_rtsp_credentials_are_encoded_and_hidden_in_repr():
    settings=Settings('192.168.1.100','camera@example','secret@:/')
    assert 'camera%40example:secret%40%3A%2F@' in settings.rtsp_url()
    assert 'secret' not in repr(settings)


@pytest.mark.parametrize('options',[{'host':''},{'port':0},{'threshold':float('nan')},{'cooldown':-1},{'stream':'bad'}])
def test_invalid_config(options):
    with pytest.raises(ValueError):
        Settings(**dict(dict(host='192.168.1.100',username='a',password='b'),**options))


def test_static_scene_and_motion_cooldown():
    detector=MotionDetector(cooldown=5,warmup=2)
    blank=np.zeros((360,640,3),dtype=np.uint8)
    changed=blank.copy()
    changed[80:220,50:250]=255
    assert detector.observe(blank,0) is None
    assert detector.observe(blank,1) is None
    assert detector.observe(blank,2) is None
    assert detector.observe(changed,3)>.02
    assert detector.observe(blank,4) is None
    assert detector.observe(changed,9)>.02


def test_event_survives_reopen(tmp_path):
    path=tmp_path/'events.sqlite'
    store=EventStore(path)
    event=store.record('motion',.1)
    store.close()
    with sqlite3.connect(path) as connection:
        assert connection.execute('SELECT kind,motion_ratio FROM events').fetchone()==('motion',.1)
    assert event['received_at'].endswith('+00:00')

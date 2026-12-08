from contextlib import closing
from threading import Event

import numpy as np
import pytest

from tapo_monitor.person import MotionPersonChecks
from tapo_monitor.store import EventStore


@pytest.mark.parametrize(('score', 'expected'), [(0.8, True), (0.7, True), (0.69, False)])
def test_check_attaches_to_original_motion(tmp_path, score, expected):
    frame = np.ones((8, 8, 3), dtype=np.uint8)
    release = Event()

    class Detector:
        def best_score(self, image):
            assert release.wait(5)
            assert image.all()
            return score

    with closing(EventStore(tmp_path/'events.sqlite')) as store:
        first = store.record('motion', .05)
        with closing(MotionPersonChecks(store, .7, Detector)) as checks:
            checks.start_event(first['id'], frame, 0)
            checks.finish_event()
            frame.fill(0)
            second = store.record('motion', .06)
            checks.start_event(second['id'], frame, 1)
            release.set()
        page = store.page('motion', 10, 0)
        unchecked, checked = page['items']
        assert page['total'] == page['motion_last_24h'] == 2
        assert unchecked['person_detected'] is None
        assert checked['id'] == first['id']
        assert checked['person_detected'] is expected
        assert checked['person_score'] == score


def test_failed_inference_preserves_motion_event(tmp_path):
    class Detector:
        def best_score(self, image):
            raise RuntimeError('test error')

    with closing(EventStore(tmp_path/'events.sqlite')) as store:
        event = store.record('motion', .05)
        with closing(MotionPersonChecks(store, .7, Detector)) as checks:
            checks.start_event(event['id'], np.zeros((8, 8, 3), dtype=np.uint8), 0)
        [row] = store.page('all', 5, 0)['items']
        assert row['person_detected'] is None and row['id'] == event['id']


@pytest.mark.parametrize(('person_score', 'hand_score', 'expected'), [
    (.7, None, None),              # Person wins. Hand detector must not run.
    (.69, .7, True),               # Independent hand threshold.
    (.01, .69, False),
    (.3, None, None),              # Hand failure preserves the person result.
])
def test_hand_fallback(tmp_path, person_score, hand_score, expected):
    frame = np.ones((8, 8, 3), dtype=np.uint8)
    calls = []

    class Person:
        def best_score(self, image):
            return person_score

    class Hand:
        def best_score(self, image):
            calls.append(1)
            assert np.array_equal(image, frame)
            if hand_score is None:
                raise RuntimeError('hand model unavailable')
            return hand_score

    with closing(EventStore(tmp_path/'events.sqlite')) as store:
        event = store.record('motion', .1)
        with closing(MotionPersonChecks(store, .7, Person, Hand)) as checks:
            checks.start_event(event['id'], frame, 0)
        [row] = store.page('all', 5, 0)['items']
        assert len(calls) == int(person_score < .7)
        assert row['person_detected'] is (person_score >= .7)
        assert row['hand_detected'] is expected
        assert row['hand_score'] == hand_score


def test_followup_frame_and_motion_crop_share_original_event(tmp_path):
    blank = np.zeros((40, 80, 3), dtype=np.uint8)
    hand = blank.copy()
    hand[:, -20:] = 255

    class Person:
        def best_score(self, frame):
            return 0.1

    class Hand:
        def best_score(self, frame):
            return 0.9 if frame.shape[:2] == (32, 32) and frame.any() else 0.1

    with closing(EventStore(tmp_path/'events.sqlite')) as store:
        event = store.record('motion', .1)
        with closing(MotionPersonChecks(store, .7, Person, Hand)) as checks:
            checks.start_event(event['id'], blank, 0, center=(1., .5))
            checks.sample(blank, .3)
            checks.sample(hand, .61)
            assert not checks.frames
        [row] = store.page('all', 5, 0)['items']
        assert row['id'] == event['id']
        assert row['hand_detected'] and row['hand_score'] == .9


def test_late_frame_excluded_and_later_person_has_priority(tmp_path):
    class Person:
        def best_score(self, frame):
            return .95 if frame.any() else .1

    class Hand:
        def best_score(self, frame):
            return .8

    blank = np.zeros((16, 16, 3), dtype=np.uint8)
    with closing(EventStore(tmp_path/'events.sqlite')) as store:
        for index, delay in enumerate((.5, 1.5)):
            event = store.record('motion', .1)
            with closing(MotionPersonChecks(store, .7, Person, Hand)) as checks:
                checks.start_event(event['id'], blank, 0)
                checks.sample(blank + 1, delay)
            row = store.page('all', 1, 0)['items'][0]
            assert row['person_detected'] is (index == 0)
            assert row['hand_detected'] is (None if index == 0 else True)

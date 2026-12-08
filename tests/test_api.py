from fastapi.testclient import TestClient
from tapo_monitor.api import create_app
from tapo_monitor.config import Settings
from tapo_monitor.store import EventStore


class FakeWorker:
    def __init__(self,settings):
        self.stopped=False
    def start(self): pass
    def stop(self): self.stopped=True
    def frame(self): return None
    def status(self):
        return dict(connection='unavailable',last_frame_at=None,width=None,height=None,last_motion_at=None,started_at='2026-12-08T10:00:00+00:00')


def test_api_status_privacy_and_missing_preview(tmp_path):
    settings=Settings('192.168.1.42','private-name','private-password',database=str(tmp_path/'db.sqlite'))
    with TestClient(create_app(settings,FakeWorker)) as client:
        response=client.get('/api/status')
        assert response.status_code==200
        assert response.json()['connection']=='unavailable'
        assert 'private-' not in response.text and '192.168' not in response.text
        assert client.get('/api/frame.jpg').status_code==503
        worker=client.app.state.worker
    assert worker.stopped


def test_events_filter_pagination_and_summary(tmp_path):
    settings=Settings('camera.local','test','test',database=str(tmp_path/'db.sqlite'))
    store=EventStore(settings.database)
    store.record('connected')
    for _ in range(3):store.record('motion',.1)
    store.close()
    with TestClient(create_app(settings,FakeWorker)) as client:
        result=client.get('/api/events?kind=motion&limit=2&offset=1').json()
        assert result['total']==3 and len(result['items'])==2
        assert result['motion_last_24h']==3
        assert all(event['kind']=='motion' for event in result['items'])
        assert result['items'][0]['id']>result['items'][1]['id']
        assert client.get('/api/events?limit=500').status_code==422
        assert client.get('/api/events?kind=invalid').status_code==422

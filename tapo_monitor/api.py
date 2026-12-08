from contextlib import asynccontextmanager
import asyncio
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import Response
from fastapi.staticfiles import StaticFiles

from tapo_monitor.config import Settings
from tapo_monitor.store import EventStore
from tapo_monitor.worker import CameraWorker


def create_app(settings=None,worker_factory=CameraWorker):
    @asynccontextmanager
    async def lifespan(app):
        configuration=settings or Settings.from_env()
        store=EventStore(configuration.database)
        app.state.store=store
        worker=worker_factory(configuration)
        app.state.worker=worker
        app.state.configuration=configuration
        worker.start()
        try:
            yield
        finally:
            await asyncio.to_thread(worker.stop)
            store.close()

    app=FastAPI(title='Tapo Camera Monitor',lifespan=lifespan)

    @app.get('/api/status')
    def status():
        configuration=app.state.configuration
        return dict(camera='Tapo C200',stream=configuration.stream,
                    motion_threshold=configuration.threshold,cooldown_seconds=configuration.cooldown,
                    **app.state.worker.status())

    @app.get('/api/events')
    def events(limit:int=Query(20,ge=1,le=100),offset:int=Query(0,ge=0),
               kind:Literal['all','motion','connected','connection_lost','connection_unavailable','worker_error']='all'):
        return app.state.store.page(kind,limit,offset)

    @app.get('/api/frame.jpg')
    def frame():
        data=app.state.worker.frame()
        if data is None:
            raise HTTPException(503,'No current camera frame available')
        return Response(data,media_type='image/jpeg',headers={'Cache-Control':'no-store, max-age=0','X-Content-Type-Options':'nosniff'})

    directory=Path(__file__).resolve().parent.parent/'frontend'/'dist'
    if directory.is_dir():
        app.mount('/',StaticFiles(directory=directory,html=True),name='dashboard')
    return app


app=create_app()

# Tapo Camera Monitor

Tapo Camera Monitor turns a Tapo C200's local RTSP stream into a searchable history of motion and connection events. When something moves, the backend samples a few frames and checks whether a person or a human hand is visible. A React dashboard shows the camera status, an optional live preview, and the result for each event. Frames stay in memory. PostgreSQL keeps the timestamps, motion measurements, and model decisions.

![Tapo Camera Monitor dashboard with a live camera preview, camera details, and recent motion events](docs/screenshots/dashboard-live.jpg)

## Run locally with Docker Compose

You need Docker Compose and a C200 reachable from the Docker host. In the Tapo mobile app, open the camera's **Settings → Advanced Settings → Camera Account** and create credentials for local streaming. Use these credentials and the camera's LAN address in the steps below. [TP-Link camera setup guide](https://www.tp-link.com/us/support/faq/2680/)

1. From the project root, copy the configuration template on first setup:

   ```sh
   cp -n .env.example .env
   ```

2. Edit `.env`. Set `CAMERA_HOST`, `CAMERA_USERNAME`, and `CAMERA_PASSWORD`. Generate a separate database password with `openssl rand -hex 32` and set `POSTGRES_PASSWORD` before the first start. Keep that password when reusing the database volume. Single-quote camera credentials containing a literal dollar sign.

3. Start the dashboard and database. The first build downloads the CPU PyTorch packages and person model weights.

   ```sh
   docker compose up --build -d --wait
   ```

4. Open the [dashboard](http://127.0.0.1:8001/) and check that it says **Camera connected**. Walk across the camera's view, then look for a new **Motion detected** row in **Activity history**. To try the hand check, move an open palm into view with your torso outside the frame. The default cooldown between motion events is ten seconds.

**Show live view** displays the latest JPEG. Monitoring continues when the preview is hidden or the browser is closed, as long as the dashboard service is running. The dashboard binds to the host's loopback interface and is intended for local use.

```sh
docker compose ps       # Show service health
docker compose down     # Stop the app and preserve the event volume
docker compose up -d --wait
```

## From a camera frame to a detection

1. **Motion trigger.** OpenCV resizes consecutive frames to 640 × 360, converts them to grayscale, and filters noise. After a ten-frame warmup, a change in at least 2% of pixels triggers a motion event by default. Camera movement and lighting changes can also trigger it.
2. **Person check.** The worker collects the trigger frame and up to two more around 0.3 and 0.6 seconds later. In a background thread, PyTorch runs the pretrained **SSDLite320 MobileNetV3** detector on those frames. If the highest score for the COCO category `person` reaches the threshold, the event shows **Person detected**. [Torchvision model](https://docs.pytorch.org/vision/stable/models/generated/torchvision.models.detection.ssdlite320_mobilenet_v3_large.html)
3. **Hand check.** If the person scores stay below threshold, OpenCV runs a **MediaPipe palm detector** on each sampled frame until it finds a match. When needed, it also checks a square crop centered on the motion, giving a small hand more detail in the model's 192 × 192 input. A score of at least 0.70 produces **Human hand detected**. The ONNX weights ship with the project. [OpenCV Zoo model](https://github.com/opencv/opencv_zoo/tree/48b10fa505aeb51fbd127fc60a5c660040e823b7/models/palm_detection_mediapipe) · [Bundled license](tapo_monitor/models/LICENSE)

**Reading the history.** *Changed pixels* is the fraction of the scene that changed between two frames. The score on a positive detection badge comes from the relevant model. **No person or hand detected** means both checks ran below their thresholds. **Not checked** can mean analysis is pending, disabled, unavailable, or was busy with another event. Older events may have only a person result. A partially visible palm can be missed, and a close-up hand can score highly enough on the person model to take priority. Event counts measure triggers, so the same person can appear in several rows.

## Architecture and API

The `dashboard` container opens one RTSP connection, runs OpenCV and the models, and serves both FastAPI and the compiled React/TypeScript frontend. The browser polls for status and history every two seconds. The `db` container runs PostgreSQL 17 on the internal Compose network. Each model result is linked to its original motion event by ID.

| Endpoint | What it returns |
| --- | --- |
| `GET /api/status` | Connection state, resolution, last frame time, and motion settings |
| `GET /api/events?kind=motion&limit=15&offset=0` | A newest-first page of events with motion ratios and available person/hand decisions and scores |
| `GET /api/frame.jpg` | The latest preview frame, or HTTP 503 while a frame is unavailable |

Try the endpoints in the [interactive API docs](http://127.0.0.1:8001/docs). To follow a motion event through the code:

| Responsibility | Source |
| --- | --- |
| Read frames and coordinate the camera worker | [worker.py](tapo_monitor/worker.py) |
| Measure motion and locate its center | [motion.py](tapo_monitor/motion.py) |
| Sample frames, run PyTorch, and select the result | [person.py](tapo_monitor/person.py) |
| Run palm detection and crop around motion | [hand.py](tapo_monitor/hand.py) |
| Persist events and expose them over HTTP | [store.py](tapo_monitor/store.py) · [api.py](tapo_monitor/api.py) |
| Fetch dashboard data and render the history | [useCameraDashboard.ts](frontend/src/hooks/useCameraDashboard.ts) · [ActivityHistory.tsx](frontend/src/components/ActivityHistory.tsx) |

## Configuration

Set these in `.env`. After changing a Compose setting, run `docker compose up -d --wait` to apply it.

| Setting | Default | Purpose |
| --- | --- | --- |
| `CAMERA_HOST`, `CAMERA_USERNAME`, `CAMERA_PASSWORD` | Required | Local camera address and Camera Account credentials |
| `POSTGRES_PASSWORD` | Required for Compose | Password used when initializing PostgreSQL |
| `CAMERA_STREAM`, `CAMERA_PORT` | `stream2`, `554` | RTSP stream and port. Use `stream1` for the main stream |
| `MOTION_THRESHOLD` | `0.02` | Minimum changed-pixel fraction |
| `MOTION_COOLDOWN_SECONDS` | `10` | Minimum time between motion events |
| `PERSON_DETECTION` | `true` in Compose, `false` standalone | Enable person inference and its hand fallback |
| `PERSON_MIN_SCORE` | `0.70` | Person detection threshold. The hand detector has its own 0.70 threshold |
| `DATABASE_PATH` | `data/events.sqlite` | SQLite file used in standalone mode |

## Development and tests

For a standalone backend, use Python 3.12 to match the Docker runtime. These commands install the development dependencies, run the tests, and exercise motion detection with generated frames. The demo and tests can run without camera credentials.

```sh
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.lock
python -m pip install --no-deps -e .
python -m pytest -q
python -m tapo_monitor.cli demo
```

With a configured camera, `python -m tapo_monitor.cli probe` reads one frame and prints its dimensions. For a terminal-only recorder, use `python -m tapo_monitor.cli run`. Run one recorder at a time so that only one process consumes the camera stream. For standalone inference, install `requirements-person.txt` (use the PyTorch CPU wheel index on Linux), set `PERSON_DETECTION=true`, and allow the first inference to download the person weights.

For frontend development, leave the Compose backend running on port 8001. With Node.js 22.12+ installed, run:

```sh
cd frontend
npm ci
npm run dev
```

Open [the Vite development server](http://127.0.0.1:5174/). It proxies `/api` calls to FastAPI. Use `npm run build` for strict TypeScript checking and a production bundle. To serve that bundle with standalone Python instead, stop the Compose dashboard and run `python -m uvicorn tapo_monitor.api:app --host 127.0.0.1 --port 8001` from the project root with the virtual environment active.

### Import existing SQLite history into PostgreSQL

Stop the standalone recorder and the dashboard before importing into a fresh PostgreSQL event volume. Run from the project root:

```sh
docker compose up -d --wait db
docker compose build dashboard
docker compose run --rm --no-deps -v "$PWD/data:/legacy:ro" dashboard python -m tapo_monitor.import_sqlite /legacy/events.sqlite
docker compose up -d --wait
```

The importer reads the SQLite file in read-only mode. It preserves event IDs, timestamps, and any stored model checks, skips matching rows on a repeat run, and rolls back if it finds conflicting records.

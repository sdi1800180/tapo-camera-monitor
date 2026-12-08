import { Sidebar } from "./components/Sidebar";
import { CameraStats } from "./components/CameraStats";
import { LivePreview } from "./components/LivePreview";
import { CameraDetails } from "./components/CameraDetails";
import { ActivityHistory } from "./components/ActivityHistory";
import { useCameraDashboard } from "./hooks/useCameraDashboard";
import { formatTime } from "./formatTime";
import type { Status } from "./api";

function cameraConnection(status: Status | undefined, requestFailed: boolean) {
  if (requestFailed)
    return { online: false, label: "Backend unavailable", detail: "Unknown" };
  if (!status)
    return { online: false, label: "Connecting…", detail: "Waiting" };
  if (status.connection !== "connected") {
    return {
      online: false,
      label: `Camera ${status.connection}`,
      detail: "Waiting",
    };
  }

  const lastFrameTime = status.last_frame_at
    ? Date.parse(status.last_frame_at)
    : NaN;
  if (Date.now() - lastFrameTime <= 10_000) {
    return { online: true, label: "Camera connected", detail: "Online" };
  }
  return { online: false, label: "Stream stalled", detail: "Waiting" };
}

export function App() {
  const { data, error, updated, kind, page, changeKind, setPage, refreshNow } =
    useCameraDashboard();
  const status = data?.status;
  const events = data?.events;
  const {
    online,
    label: connectionLabel,
    detail,
  } = cameraConnection(status, error);
  return (
    <div className="shell">
      <Sidebar />
      <main id="overview">
        <header>
          <span>
            Workspace <span className="muted">/ Camera overview</span>
          </span>
          <a href="/docs" target="_blank" rel="noreferrer">
            API docs
          </a>
        </header>
        <div className="content">
          <section className="heading">
            <div>
              <p className="eyebrow">HOME MONITORING</p>
              <h1>A little peace of mind.</h1>
              <p className="subtitle">
                Your camera, connection, and activity — all in one place.
              </p>
            </div>
            <div className={`connection ${online ? "online" : ""}`}>
              <i />
              {connectionLabel}
            </div>
          </section>
          {error && (
            <div role="alert" className="error">
              Could not refresh the dashboard. Showing the last available data.
              Check that the backend is running.
            </div>
          )}

          <CameraStats status={status} events={events} />
          <div className="monitor-grid">
            <LivePreview connected={online} />
            <CameraDetails status={status} connection={detail} />
          </div>
          <ActivityHistory
            events={events}
            kind={kind}
            page={page}
            onKindChange={changeKind}
            onPageChange={setPage}
            onRefresh={refreshNow}
          />
          <footer className="page-footer">
            <span>TAPO CAMERA MONITOR · LOCAL WORKSPACE</span>
            <span aria-live="polite">
              Updated {formatTime(updated)} · refreshes every 2s
            </span>
          </footer>
        </div>
      </main>
    </div>
  );
}

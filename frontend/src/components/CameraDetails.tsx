import type { Status } from "../api";
import { formatTime } from "../formatTime";
export function CameraDetails({
  status,
  connection,
}: {
  status?: Status;
  connection: string;
}) {
  return (
    <section className="camera-panel">
      <div className="panel-heading">
        <h2>Camera details</h2>
        <span className="device-icon">▣</span>
      </div>
      <div className="device-illustration" aria-hidden="true">
        <div className="camera-body">
          <div className="camera-lens">
            <i />
          </div>
        </div>
        <div className="camera-base" />
      </div>
      <h3>Tapo C200</h3>
      <p className="muted">Pan / tilt indoor camera</p>
      <dl>
        <div>
          <dt>Connection</dt>
          <dd>{connection}</dd>
        </div>
        <div>
          <dt>Last frame</dt>
          <dd>{formatTime(status?.last_frame_at)}</dd>
        </div>
        <div>
          <dt>Motion threshold</dt>
          <dd>
            {status
              ? `${(status.motion_threshold * 100).toFixed(0)}% pixels`
              : "—"}
          </dd>
        </div>
        <div>
          <dt>Event cooldown</dt>
          <dd>{status ? `${status.cooldown_seconds} seconds` : "—"}</dd>
        </div>
        <div>
          <dt>Storage</dt>
          <dd>Event metadata only</dd>
        </div>
      </dl>
      <p className="device-note">
        Motion detection uses image differences, not face recognition. Camera
        movement and lighting changes can trigger events.
      </p>
    </section>
  );
}

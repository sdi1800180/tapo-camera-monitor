import type { Status, Events } from "../api";
import { formatTime } from "../formatTime";

interface StatCardProps {
  label: string;
  value: string | number;
  detail: string;
}

function StatCard({ label, value, detail }: StatCardProps) {
  return (
    <article>
      <span>{label}</span>
      <strong>{value}</strong>
      <small>{detail}</small>
    </article>
  );
}

export function CameraStats({
  status,
  events,
}: {
  status?: Status;
  events?: Events;
}) {
  const lastMotion = events?.last_motion_at;
  const resolution =
    status?.width && status.height ? `${status.width} × ${status.height}` : "—";

  return (
    <section className="stats" aria-label="Camera statistics">
      <StatCard
        label="CAMERA"
        value={status?.camera ?? "—"}
        detail="Indoor · RTSP connection"
      />
      <StatCard
        label="MOTION · LAST 24 HOURS"
        value={events?.motion_last_24h ?? "—"}
        detail="Recorded motion events"
      />
      <StatCard
        label="LAST MOTION"
        value={formatTime(lastMotion)}
        detail={
          lastMotion
            ? new Date(lastMotion).toLocaleDateString()
            : "No motion recorded yet"
        }
      />
      <StatCard
        label="STREAM RESOLUTION"
        value={resolution}
        detail={status?.stream ?? "Waiting for stream"}
      />
    </section>
  );
}

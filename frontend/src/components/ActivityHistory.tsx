import { EVENTS_PER_PAGE, type Events } from "../api";

interface ActivityHistoryProps {
  events?: Events;
  kind: string;
  page: number;
  onKindChange: (kind: string) => void;
  onPageChange: (page: number) => void;
  onRefresh: () => void;
}
const labels: Record<string, string> = {
  motion: "Motion detected",
  connected: "Camera connected",
  connection_lost: "Connection lost",
  connection_unavailable: "Camera unavailable",
  worker_error: "Processing error",
};

function DetectionResult({ event }: { event: Events["items"][number] }) {
  if (event.kind !== "motion") return <>—</>;
  if (event.person_detected == null) return <>Not checked</>;

  if (!event.person_detected && !event.hand_detected) {
    return event.hand_detected === false ? (
      <>No person or hand detected</>
    ) : (
      <>No person detected · Hand not checked</>
    );
  }

  const label = event.person_detected
    ? "Person detected"
    : "Human hand detected";
  const score = event.person_detected ? event.person_score : event.hand_score;
  return (
    <span
      className="event-tag motion"
      title={score != null ? `Model score: ${score.toFixed(2)}` : undefined}
    >
      {label}
    </span>
  );
}

function EventRow({ event }: { event: Events["items"][number] }) {
  return (
    <tr>
      <td>
        <span
          className={`event-tag ${event.kind === "motion" ? "motion" : ""}`}
        >
          {labels[event.kind] ?? event.kind}
        </span>
      </td>
      <td>{new Date(event.received_at).toLocaleString()}</td>
      <td>
        {event.motion_ratio === null
          ? "—"
          : `${(event.motion_ratio * 100).toFixed(2)}%`}
      </td>
      <td>
        <DetectionResult event={event} />
      </td>
      <td className="muted">#{event.id}</td>
    </tr>
  );
}

export function ActivityHistory({
  events,
  kind,
  page,
  onKindChange,
  onPageChange,
  onRefresh,
}: ActivityHistoryProps) {
  return (
    <section className="activity" id="activity">
      <div className="panel-heading">
        <div>
          <h2>Activity history</h2>
          <p>Motion and connection events stored locally.</p>
        </div>
        <div className="activity-actions">
          <label>
            <span className="sr-only">Event type</span>
            <select
              value={kind}
              onChange={(event) => {
                onKindChange(event.target.value);
              }}
            >
              <option value="all">All activity</option>
              {Object.entries(labels).map(([key, label]) => (
                <option key={key} value={key}>
                  {label}
                </option>
              ))}
            </select>
          </label>
          <button onClick={onRefresh}>Refresh</button>
        </div>
      </div>
      <div className="table-scroll">
        <table>
          <thead>
            <tr>
              <th>EVENT</th>
              <th>DATE & TIME</th>
              <th>CHANGED PIXELS</th>
              <th>PERSON / HAND CHECK</th>
              <th>ID</th>
            </tr>
          </thead>
          <tbody>
            {events?.items.map((event) => (
              <EventRow key={event.id} event={event} />
            ))}
          </tbody>
        </table>
        {!events?.items.length && (
          <p className="empty">
            {events ? "No events in this view yet." : "Loading activity…"}
          </p>
        )}
      </div>
      <div className="pagination">
        <span>{events?.total ?? 0} events · newest first</span>
        <div>
          <button disabled={page === 0} onClick={() => onPageChange(page - 1)}>
            Previous
          </button>
          <span>Page {page + 1}</span>
          <button
            disabled={!events || (page + 1) * EVENTS_PER_PAGE >= events.total}
            onClick={() => onPageChange(page + 1)}
          >
            Next
          </button>
        </div>
      </div>
    </section>
  );
}

import { useState } from "react";
import { useLiveFrame } from "../hooks/useLiveFrame";

function placeholderTitle(
  visible: boolean,
  connected: boolean,
  failed: boolean,
) {
  if (!visible) return "Your live view is hidden";
  if (!connected) return "Waiting for the camera";
  if (failed) return "Preview temporarily unavailable";
  return "Loading live view…";
}

export function LivePreview({ connected }: { connected: boolean }) {
  const [visible, setVisible] = useState(false);
  const { source, failed } = useLiveFrame(visible && connected);

  return (
    <section className="preview-panel" id="preview">
      <div className="panel-heading">
        <div>
          <h2>Live view</h2>
          <p>Private stream · local network</p>
        </div>
        <button
          className={visible ? "" : "primary"}
          onClick={() => setVisible((current) => !current)}
        >
          {visible ? "Hide live view" : "Show live view"}
        </button>
      </div>
      <div className="video-surface">
        {visible && connected && source && !failed ? (
          <img src={source} alt="Live image from your Tapo C200 camera" />
        ) : (
          <div className="video-placeholder">
            <div className="camera-symbol" aria-hidden="true">
              ▣
            </div>
            <h3>{placeholderTitle(visible, connected, failed)}</h3>
            <p>
              {!visible
                ? "Show the stream when you need it. Monitoring continues in the background."
                : "The preview will resume when a current frame is available."}
            </p>
          </div>
        )}
        <div className="video-label">
          <span className={connected ? "live-dot" : "offline-dot"} />
          {connected ? "CAMERA ONLINE" : "CAMERA OFFLINE"}
          <span className="no-recording">NOT RECORDING</span>
        </div>
      </div>
      <div className="preview-foot">
        <span>Images stay in memory. No video or audio is saved.</span>
        <span>Preview updates ~2–3 times / second</span>
      </div>
    </section>
  );
}

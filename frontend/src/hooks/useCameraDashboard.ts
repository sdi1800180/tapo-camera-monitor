import { useEffect, useState } from "react";
import { loadDashboard, type DashboardSnapshot } from "../api";

const POLL_INTERVAL_MS = 2000;
const REQUEST_TIMEOUT_MS = 8000;

export function useCameraDashboard() {
  const [data, setData] = useState<DashboardSnapshot | null>(null);
  const [error, setError] = useState(false);
  const [updated, setUpdated] = useState<string | null>(null);
  const [kind, setKind] = useState("all");
  const [page, setPage] = useState(0);
  const [revision, setRevision] = useState(0);

  useEffect(() => {
    let disposed = false;
    let controller = new AbortController();
    let timer: ReturnType<typeof setTimeout>;

    async function refresh() {
      controller = new AbortController();
      const timeout = setTimeout(() => controller.abort(), REQUEST_TIMEOUT_MS);
      try {
        const next = await loadDashboard(kind, page, controller.signal);
        if (!disposed) {
          setData(next);
          setError(false);
          setUpdated(new Date().toISOString());
        }
      } catch {
        if (!disposed) setError(true);
      } finally {
        clearTimeout(timeout);
        if (!disposed) timer = setTimeout(refresh, POLL_INTERVAL_MS);
      }
    }

    void refresh();

    return () => {
      disposed = true;
      controller.abort();
      clearTimeout(timer);
    };
  }, [kind, page, revision]);

  function changeKind(nextKind: string) {
    setKind(nextKind);
    setPage(0);
  }

  function refreshNow() {
    setRevision((value) => value + 1);
  }

  return { data, error, updated, kind, page, changeKind, setPage, refreshNow };
}

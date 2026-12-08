import { useEffect, useState } from "react";

export function useLiveFrame(enabled: boolean) {
  const [source, setSource] = useState<string | null>(null);
  const [failed, setFailed] = useState(false);
  useEffect(() => {
    if (!enabled) {
      setSource(null);
      return;
    }
    const controller = new AbortController();
    let timer: ReturnType<typeof setTimeout>;
    let objectUrl: string | null = null;
    let disposed = false;

    async function update() {
      try {
        const response = await fetch("/api/frame.jpg", {
          signal: controller.signal,
          cache: "no-store",
        });
        if (!response.ok) throw new Error();
        const blob = await response.blob();
        if (!disposed) {
          const next = URL.createObjectURL(blob);
          if (objectUrl) URL.revokeObjectURL(objectUrl);
          objectUrl = next;
          setSource(next);
          setFailed(false);
        }
      } catch {
        if (!disposed) {
          setFailed(true);
          setSource(null);
        }
      } finally {
        if (!disposed) timer = setTimeout(update, 350);
      }
    }

    void update();

    return () => {
      disposed = true;
      controller.abort();
      clearTimeout(timer);
      if (objectUrl) URL.revokeObjectURL(objectUrl);
    };
  }, [enabled]);

  return { source, failed };
}

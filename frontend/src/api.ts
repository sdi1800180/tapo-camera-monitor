import { z } from "zod";

const statusSchema = z.object({
  camera: z.string(),
  stream: z.string(),
  motion_threshold: z.number(),
  cooldown_seconds: z.number(),
  connection: z.enum(["connecting", "connected", "unavailable", "stopped"]),
  last_frame_at: z.string().nullable(),
  width: z.number().nullable(),
  height: z.number().nullable(),
  last_motion_at: z.string().nullable(),
  started_at: z.string(),
});

const eventSchema = z.object({
  id: z.number(),
  received_at: z.string(),
  kind: z.string(),
  motion_ratio: z.number().nullable(),
  person_detected: z.boolean().nullish(),
  person_score: z.number().nullish(),
  hand_detected: z.boolean().nullish(),
  hand_score: z.number().nullish(),
});

const eventsSchema = z.object({
  items: z.array(eventSchema),
  total: z.number(),
  motion_last_24h: z.number(),
  last_motion_at: z.string().nullable(),
  limit: z.number(),
  offset: z.number(),
});

export type Status = z.infer<typeof statusSchema>;
export type Events = z.infer<typeof eventsSchema>;
export const EVENTS_PER_PAGE = 15;
export type DashboardSnapshot = { status: Status; events: Events };

async function get<T>(path: string, schema: z.ZodType<T>, signal: AbortSignal) {
  const response = await fetch(path, { signal, cache: "no-store" });
  if (!response.ok) throw new Error(`Request failed (${response.status})`);
  return schema.parse(await response.json());
}

export async function loadDashboard(
  kind: string,
  page: number,
  signal: AbortSignal,
) {
  const query = new URLSearchParams({
    kind,
    limit: String(EVENTS_PER_PAGE),
    offset: String(page * EVENTS_PER_PAGE),
  });

  const [status, events] = await Promise.all([
    get("/api/status", statusSchema, signal),
    get(`/api/events?${query}`, eventsSchema, signal),
  ]);
  return { status, events };
}

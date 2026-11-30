import "server-only";
import {
  samples,
  events,
  type LiveStream,
  type LiveEvent,
  type StreamStatus,
} from "./catalog";
const origin = process.env.LIVE_API_ORIGIN;
export const demo = !origin;
interface Page<T> {
  results: T[];
  next: string | null;
}
async function list<T>(path: string): Promise<T[]> {
  const root = new URL(origin!);
  let next: URL | null = new URL(path, root);
  const rows: T[] = [];
  const visited = new Set<string>();
  while (next) {
    if (next.origin !== root.origin || visited.has(next.href))
      throw Error("Invalid API pagination");
    visited.add(next.href);
    const response = await fetch(next, { cache: "no-store" });
    if (!response.ok) throw Error("API unavailable");
    const data: Page<T> = await response.json();
    rows.push(...data.results);
    next = data.next ? new URL(data.next, root) : null;
  }
  return rows;
}
interface Broadcast {
  id: string;
  artist_uuid: string;
  viewers: number;
  total_views: number;
  artist_photo: string;
  artist_bio: string;
  followers: number;
  artist_name: string;
  title: string;
  description: string;
  category: string;
  thumbnail: string | null;
  status: StreamStatus;
}
export async function streams(): Promise<LiveStream[]> {
  if (demo) return samples;
  return (await list<Broadcast>("/api/broadcasts/")).map((b) => ({
    slug: b.id,
    title: b.title,
    description: b.description,
    category: b.category,
    status: b.status,
    artist: {
      username: b.artist_uuid,
      name: b.artist_name,
      photo: b.artist_photo || "",
      bio: b.artist_bio,
      followers: b.followers,
    },
    image: b.thumbnail || "",
    stats: { viewers: b.viewers, total: b.total_views },
    preview: false,
  }));
}
export async function schedule(): Promise<LiveEvent[]> {
  if (demo) return events;
  const rows = await list<{
    id: string;
    title: string;
    poster: string;
    starts_at: string;
    state: string;
    online: boolean;
    artist_uuid: string;
    artist_name: string;
  }>("/api/live-events/");
  return rows
    .filter(
      (e) =>
        e.online &&
        Date.parse(e.starts_at) > Date.now() &&
        ["PUBLISHED", "SALES_OPEN", "SALES_CLOSED"].includes(e.state),
    )
    .map((e) => ({
      id: e.id,
      artist: e.artist_uuid,
      artistName: e.artist_name,
      preview: false,
      title: e.title,
      image: e.poster,
      date: new Date(e.starts_at).toLocaleString("fa-IR", {
        timeZone: "Asia/Tehran",
      }),
      status: e.state,
    }));
}

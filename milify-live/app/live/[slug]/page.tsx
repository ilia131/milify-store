import { notFound } from "next/navigation";
import { streams } from "@/lib/service";
import {
  VideoPlayer,
  FollowButton,
  Share,
  LiveChat,
} from "@/components/interaction";
import { count } from "@/lib/catalog";
import { ArtistCard } from "@/components/discovery";
export default async function Page({
  params,
}: {
  params: Promise<{ slug: string }>;
}) {
  const { slug } = await params;
  const s = (await streams()).find((s) => s.slug === slug);
  if (!s) notFound();
  const origin = process.env.LIVE_HLS_ORIGIN;
  const src = s.preview
    ? "/art/studio-preview.mp4"
    : s.status === "live" && origin
      ? new URL("/" + slug + "/index.m3u8", origin).href
      : null;
  return (
    <div className="watch">
      <div>
        <VideoPlayer s={s} source={src} />
        <small>
          {s.category} · {count(s.stats.viewers)} بیننده
        </small>
        <h1>{s.title}</h1>
        <ArtistCard s={s} />
        <p>{s.description}</p>
        <div className="row">
          <FollowButton s={s} />
          <Share />
        </div>
      </div>
      <LiveChat s={s} />
    </div>
  );
}

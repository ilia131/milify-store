import { notFound } from "next/navigation";
import { streams, schedule } from "@/lib/service";
import { Grid, Heading, EventCard } from "@/components/discovery";
import { FollowButton } from "@/components/interaction";
export default async function Page({
  params,
}: {
  params: Promise<{ username: string }>;
}) {
  const { username } = await params;
  const rows = (await streams()).filter((s) => s.artist.username === username);
  const events = (await schedule()).filter((e) => e.artist === username);
  const s = rows[0];
  if (!s) notFound();
  return (
    <>
      <div
        className="hero profile"
        style={{ backgroundImage: "url(" + s.image + ")" }}
      >
        <div className="heroText">
          <small>کانال هنرمند</small>
          <h1>{s.artist.name}</h1>
          <p>{s.artist.bio}</p>
          <p>
            دنبال‌کننده · {s.artist.followers ?? "—"} | بازدید اجراها ·{" "}
            {rows
              .reduce((sum, r) => sum + (r.stats.total ?? 0), 0)
              .toLocaleString("fa-IR")}
          </p>
          <FollowButton s={s} />
        </div>
      </div>
      <Heading title="اجراهای جاری" />
      <Grid items={rows.filter((s) => s.status === "live")} />
      {events.length > 0 && (
        <>
          <Heading title="رویدادهای پیش رو" />
          <div className="grid">
            {events.map((e) => (
              <EventCard event={e} key={e.id} />
            ))}
          </div>
        </>
      )}
      <Heading title="اجراهای گذشته" />
      <Grid items={rows.filter((s) => s.status === "ended")} />
    </>
  );
}

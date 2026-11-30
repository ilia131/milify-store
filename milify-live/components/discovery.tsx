import { Reminder } from "./interaction";
import Link from "next/link";
import {
  AudioLines,
  ArrowUpLeft,
  Eye,
  Radio,
  Play,
  BadgeCheck,
  CalendarDays,
} from "lucide-react";
import { type LiveStream, type LiveEvent, count } from "@/lib/catalog";
export function LiveBadge() {
  return (
    <span className="badge">
      <i /> زنده
    </span>
  );
}
export function ArtistCard({ s }: { s: LiveStream }) {
  return (
    <Link className="artist" href={"/artist/" + s.artist.username}>
      {s.artist.photo && <img src={s.artist.photo} alt="" />}
      <span>{s.artist.name}</span>
      {s.preview && <BadgeCheck size={14} color="#50c736" />}
    </Link>
  );
}
export function LiveStreamCard({ s }: { s: LiveStream }) {
  return (
    <article className="card">
      <Link href={"/live/" + s.slug} className="thumb">
        {s.image && <img src={s.image} alt="" />}
        <span className="over">{s.status === "live" && <LiveBadge />}</span>
        <span className="view">
          <Eye size={13} />
          {count(s.stats.viewers)}
        </span>
      </Link>
      <small>{s.category}</small>
      <h3>
        <Link href={"/live/" + s.slug}>{s.title}</Link>
      </h3>
      <ArtistCard s={s} />
    </article>
  );
}
export function FeaturedStream({ s }: { s: LiveStream }) {
  return (
    <section
      className="hero"
      style={{
        backgroundImage: s.image
          ? 'url("' + encodeURI(s.preview && s.slug === "kagan-session" ? "/art/featured-studio.jpg" : s.image) + '")'
          : undefined,
      }}
    >
      <div className="heroText">
        <div className="row">
          {s.status === "live" && <LiveBadge />}
          <span>{s.category}</span>
        </div>
        <h1>{s.title}</h1>
        <ArtistCard s={s} />
        <p>{s.description}</p>
        <Link className="primary" href={"/live/" + s.slug}>
          <Play size={16} fill="currentColor" />
          تماشای اجرا
        </Link>
      </div>
      <AudioLines className="watermark" />
    </section>
  );
}
export function Grid({ items }: { items: LiveStream[] }) {
  return items.length ? (
    <div className="grid">
      {items.map((s) => (
        <LiveStreamCard key={s.slug} s={s} />
      ))}
    </div>
  ) : (
    <EmptyState />
  );
}
export function EmptyState() {
  return (
    <p className="panel muted">در حال حاضر موردی برای نمایش وجود ندارد.</p>
  );
}
export function Heading({ title, to }: { title: string; to?: string }) {
  return (
    <div className="sectionhead">
      <h2>{title}</h2>
      {to && (
        <Link href={to}>
          مشاهده همه <ArrowUpLeft size={15} />
        </Link>
      )}
    </div>
  );
}
export function CategoryCard({
  name,
  items,
}: {
  name: string;
  items: LiveStream[];
}) {
  return (
    <Link
      className="category"
      href={"/search?category=" + encodeURIComponent(name)}
    >
      <Radio />
      <strong>{name}</strong>
      <small>
        {count(
          items.filter((s) => s.category === name && s.status === "live")
            .length,
        )}{" "}
        اجرای زنده
      </small>
    </Link>
  );
}
export function EventCard({ event: e }: { event: LiveEvent }) {
  return (
    <article className="panel event">
      {e.image && <img src={e.image} alt="" />}
      <div>
        <small>
          <CalendarDays size={14} /> {e.date}
        </small>
        <h3>{e.title}</h3>
        <p>
          {e.artistName} · {e.status}
        </p>
        <Reminder id={e.id} demo={e.preview} />
        <button disabled>فروش بلیت در این پنل فعال نیست</button>
      </div>
    </article>
  );
}

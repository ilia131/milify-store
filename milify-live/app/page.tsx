import { streams, schedule, demo } from "@/lib/service";
import {
  FeaturedStream,
  Grid,
  Heading,
  CategoryCard,
  EventCard,
  ArtistCard,
} from "@/components/discovery";
import { categories } from "@/lib/catalog";
import { Radio } from "lucide-react";
export default async function Home() {
  const [all, events] = await Promise.all([streams(), schedule()]);
  const live = all
    .filter((s) => s.status === "live")
    .sort((a, b) => (b.stats.viewers ?? 0) - (a.stats.viewers ?? 0));
  return (
    <>
      <div className="intro">
        <div>
          <small className="green">
            <Radio size={15} /> MILIFY LIVE
          </small>
          <h2>کشف اجراهای زنده</h2>
        </div>
        {demo && <small>محیط پیش‌نمایش</small>}
      </div>
      {live[0] && <FeaturedStream s={live[0]} />}
      <Heading title="همین حالا زنده" to="/search" />
      <Grid items={live.slice(1, 5).length ? live.slice(1, 5) : live} />
      <Heading title="مرور سبک‌های موسیقی" to="/categories" />
      <div className="cats">
        {categories.slice(0, 5).map((c) => (
          <CategoryCard key={c} name={c} items={live} />
        ))}
      </div>
      <Heading title="هنرمندان فعال" />
      <div className="row wrap">
        {live.map((s) => (
          <ArtistCard s={s} key={s.slug} />
        ))}
      </div>
      <Heading title="رویدادهای پیش رو" to="/events" />
      <div className="grid">
        {events.map((e) => (
          <EventCard key={e.id} event={e} />
        ))}
      </div>
    </>
  );
}

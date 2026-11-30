import { streams, schedule } from "@/lib/service";
import { categories } from "@/lib/catalog";
import { Grid, EventCard, Heading } from "@/components/discovery";
export default async function Page({
  searchParams,
}: {
  searchParams: Promise<{ q?: string; category?: string }>;
}) {
  const { q = "", category = "" } = await searchParams;
  const [all, events] = await Promise.all([streams(), schedule()]);
  const match = (s: string) =>
    s.toLocaleLowerCase().includes(q.trim().toLocaleLowerCase());
  return (
    <>
      <Heading title="جست‌وجو در میلی‌فای لایو" />
      <form className="filters">
        <input name="q" defaultValue={q} aria-label="عبارت جست‌وجو" />
        <select name="category" defaultValue={category} aria-label="سبک">
          <option value="">همه سبک‌ها</option>
          {categories.map((c) => (
            <option key={c}>{c}</option>
          ))}
        </select>
        <button className="primary">جست‌وجو</button>
      </form>
      <Grid
        items={all.filter(
          (s) =>
            (!category || category === s.category) &&
            match([s.title, s.artist.name, s.category].join(" ")),
        )}
      />
      {!category &&
        events
          .filter((e) => match(e.title))
          .map((e) => <EventCard key={e.id} event={e} />)}
    </>
  );
}

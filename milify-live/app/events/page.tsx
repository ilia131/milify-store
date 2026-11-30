import { schedule } from "@/lib/service";
import { EventCard, EmptyState, Heading } from "@/components/discovery";
export default async function Page() {
  const rows = await schedule();
  return (
    <>
      <Heading title="تقویم رویدادها" />
      {rows.length ? (
        <div className="grid">
          {rows.map((e) => (
            <EventCard key={e.id} event={e} />
          ))}
        </div>
      ) : (
        <EmptyState />
      )}
    </>
  );
}

"use client";
export default function ErrorPage({ reset }: { reset: () => void }) {
  return (
    <section className="panel">
      <h2>دریافت اطلاعات ممکن نشد</h2>
      <button onClick={reset}>تلاش دوباره</button>
    </section>
  );
}

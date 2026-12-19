/** Loading skeleton for dashboard pages. */
export default function DashboardLoading() {
  return (
    <div className="animate-pulse" aria-busy="true" aria-label="Loading page">
      <div className="mb-6 space-y-2.5 sm:mb-7">
        <div className="h-7 w-52 rounded-lg bg-muted" />
        <div className="h-3.5 w-full max-w-md rounded bg-muted/70" />
      </div>

      <div className="grid gap-4 sm:grid-cols-3">
        {[0, 1, 2].map((index) => (
          <div
            key={index}
            className="h-[118px] rounded-2xl border border-border bg-card"
          />
        ))}
      </div>

      <div className="mt-4 grid gap-4 lg:grid-cols-5">
        <div className="h-[302px] rounded-2xl border border-border bg-card lg:col-span-3" />
        <div className="h-[302px] rounded-2xl border border-border bg-card lg:col-span-2" />
      </div>

      <div className="mt-4 h-56 rounded-2xl border border-border bg-card" />
    </div>
  );
}

import Link from "next/link";
import { LibraryGrid } from "@/components/LibraryGrid";
import { backend } from "@/lib/backend";
import { itemStatuses, type AdminItem, type ItemStatus } from "@/lib/types";

const isStatus = (v: unknown): v is ItemStatus => typeof v === "string" && (itemStatuses as readonly string[]).includes(v);

export default async function LibraryPage({ searchParams }: PageProps<"/">) {
  const sp = await searchParams;
  const q = typeof sp.q === "string" ? sp.q.trim() : "";
  const status = isStatus(sp.status) ? sp.status : null;
  const query = new URLSearchParams();
  if (q) query.set("q", q);
  if (status) query.set("status", status);

  let items: AdminItem[] = [];
  let error: string | null = null;
  try {
    items = await backend<AdminItem[]>(`/admin/items${query.size ? `?${query}` : ""}`);
  } catch (e) {
    error = e instanceof Error ? e.message : "The backend could not be reached";
  }

  const filterHref = (s: ItemStatus | null) => {
    const p = new URLSearchParams();
    if (q) p.set("q", q);
    if (s) p.set("status", s);
    return p.size ? `/?${p}` : "/";
  };

  return (
    <>
      <div className="mb-5 flex flex-wrap items-end justify-between gap-4">
        <h1 className="text-3xl">Library</h1>
        <form role="search" action="/" className="flex w-full max-w-md gap-2">
          {status && <input type="hidden" name="status" value={status} />}
          <label htmlFor="q" className="sr-only">
            Search by name or number
          </label>
          <input id="q" name="q" type="search" defaultValue={q} placeholder="Search by name or #" className="field" />
          <button className="btn btn-secondary" type="submit">
            Search
          </button>
        </form>
      </div>
      <nav aria-label="Filter by status" className="mb-5 flex flex-wrap gap-2">
        {([null, ...itemStatuses] as const).map((s) => (
          <Link
            key={s ?? "all"}
            href={filterHref(s)}
            aria-current={s === status ? "page" : undefined}
            className={`status !text-sm !px-3 !py-1 ${s === status ? "!bg-raised !text-ink" : ""}`}
            data-status={s ?? undefined}
          >
            {s ?? "all"}
          </Link>
        ))}
      </nav>
      {error ? (
        <p role="alert" className="text-danger">
          Could not load the library: {error}
        </p>
      ) : (
        <LibraryGrid items={items} />
      )}
    </>
  );
}

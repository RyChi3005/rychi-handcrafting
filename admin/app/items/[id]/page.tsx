import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { Icon } from "@rychi/client/components/Icon";
import { ItemEditor } from "@/components/editor/ItemEditor";
import { BackendError, backend } from "@/lib/backend";
import type { AdminItem } from "@/lib/types";

async function load(id: string): Promise<AdminItem> {
  if (!/^[1-9]\d{0,9}$/.test(id)) notFound();
  try {
    return await backend<AdminItem>(`/admin/items/${id}`);
  } catch (e) {
    if (e instanceof BackendError && e.status === 404) notFound();
    throw e;
  }
}

export async function generateMetadata({ params }: PageProps<"/items/[id]">): Promise<Metadata> {
  const { id } = await params;
  return { title: `Charm #${id}` };
}

export default async function ItemPage({ params }: PageProps<"/items/[id]">) {
  const { id } = await params;
  const item = await load(id);
  return (
    <>
      <Link href="/" className="mb-4 inline-flex items-center gap-1 text-sm text-ink-2 hover:text-ink">
        <Icon name="arrowLeft" size={16} /> Library
      </Link>
      <div className="mb-6 flex flex-wrap items-center gap-3">
        <h1 className="text-3xl">{item.name.en || `Charm #${item.id}`}</h1>
        <span className="status" data-status={item.status}>
          {item.status}
        </span>
        {item.featured && <span className="text-sm font-semibold text-lilac">★ featured</span>}
        <span className="text-sm text-ink-2">
          #{item.id} · /collections/{item.ref}
        </span>
      </div>
      {item.error && (
        <p role="alert" className="mb-4 text-danger">
          {item.error}
        </p>
      )}
      <ItemEditor item={item} />
    </>
  );
}

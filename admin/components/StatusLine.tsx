import Link from "next/link";
import { backend } from "@/lib/backend";
import { when } from "@/lib/format";
import type { RecentError, Status } from "@/lib/types";
import { SyncNowButton } from "./SyncNowButton";

/** The charm an error belongs to: given for photos and charms; a describe job targets a charm. */
const itemOf = (e: RecentError) => e.item_id ?? (e.kind === "describe_item" ? e.target_id : null);

/** Pipeline health: last photo, last Immich check, queue, and every error the backend reports. */
export async function StatusLine() {
  let status: Status;
  try {
    status = await backend<Status>("/admin/status");
  } catch (e) {
    return (
      <p role="alert" className="mx-auto max-w-7xl px-4 pb-3 text-sm text-danger">
        Status unavailable: {e instanceof Error ? e.message : "backend error"}
      </p>
    );
  }
  const { queue } = status;
  const errors = status.recent_errors;
  return (
    <div className="mx-auto max-w-7xl px-4 pb-3 text-sm">
      <div className="flex flex-wrap items-center gap-x-3 gap-y-2 text-ink-2">
        <span>
          Last new photo: <strong className="text-ink">{when(status.last_new_item_at)}</strong>
        </span>
        <span aria-hidden="true">·</span>
        <span>
          Last checked Immich: <strong className="text-ink">{when(status.last_checked_at)}</strong>
          {status.worker_stale && (
            <strong role="alert" className="text-danger">
              {" "}
              · Worker may be stopped (no check in over {Math.round((2 * status.poll_seconds) / 60)} min)
            </strong>
          )}
        </span>
        <span aria-hidden="true">·</span>
        <span>
          Queue: <strong className="text-ink">{queue.queued + queue.running}</strong>
          {queue.running > 0 && <> ({queue.running} running)</>}
          {queue.failed > 0 && <span className="text-danger"> · {queue.failed} failed</span>}
        </span>
        {!status.ai_enabled && (
          <>
            <span aria-hidden="true">·</span>
            <span className="text-blush">AI off (placeholder names)</span>
          </>
        )}
        {status.ai_enabled && !status.vision_enabled && (
          <>
            <span aria-hidden="true">·</span>
            <span className="text-blush">AI vision off</span>
          </>
        )}
        <SyncNowButton />
      </div>
      {status.last_error && (
        <p role="alert" className="mt-2 text-danger">
          Immich check failed: {status.last_error}
        </p>
      )}
      {errors.length > 0 && (
        <details className="mt-2">
          <summary className="cursor-pointer text-danger">
            {errors.length} problem{errors.length === 1 ? "" : "s"} in the pipeline
          </summary>
          <ul className="mt-2 space-y-1">
            {errors.map((e, i) => (
              <li key={`${e.source}-${e.kind}-${e.target_id}-${i}`} className="text-ink-2">
                <span className="font-semibold text-ink">
                  {e.source === "job" ? `Job ${e.kind}` : e.source === "image" ? "Photo" : "Charm"} #{e.target_id}
                </span>
                {e.attempts != null && <> (attempt {e.attempts})</>}: {e.error || "no message"}
                {itemOf(e) != null && (
                  <>
                    {" "}
                    <Link className="underline" href={`/items/${itemOf(e)}`}>
                      open charm
                    </Link>
                  </>
                )}
              </li>
            ))}
          </ul>
        </details>
      )}
    </div>
  );
}

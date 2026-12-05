"use client";

import { useState } from "react";
import { Sheet } from "@rychi/client/components/Sheet";
import { deleteItem, rerunAi } from "@/app/actions";
import { ActionStatus, useAction } from "../useAction";

/** Re-run the AI description, or delete the charm for good (with a confirm). */
export function DangerZone({ itemId }: { itemId: number }) {
  const [confirming, setConfirming] = useState(false);
  const { pending, message, run } = useAction();
  return (
    <section aria-labelledby="more-title" className="space-y-3 border-t border-line pt-6">
      <h2 id="more-title" className="text-xl">
        More
      </h2>
      <div className="flex flex-wrap items-center gap-3">
        <button
          type="button"
          className="btn btn-secondary"
          disabled={pending}
          onClick={() =>
            run("AI description queued. Fields you edited stay as they are.", () => rerunAi(itemId))
          }
        >
          Re-run AI
        </button>
        <button type="button" className="btn btn-quiet !text-danger" disabled={pending} onClick={() => setConfirming(true)}>
          Delete charm…
        </button>
        <ActionStatus pending={pending} message={message} />
      </div>
      <Sheet open={confirming} onClose={() => setConfirming(false)} labelledBy="delete-title" describedBy="delete-desc">
        <div className="space-y-4 p-6">
          <h2 id="delete-title" className="text-2xl">
            Delete charm #{itemId}?
          </h2>
          <p id="delete-desc" className="text-ink-2">
            This cannot be undone. The charm, its text and its saved photos are removed, and its photos
            are not imported again from Immich.
          </p>
          <div className="flex gap-2">
            <button
              type="button"
              className="btn btn-primary"
              disabled={pending}
              onClick={() => {
                setConfirming(false);
                run("Deleted.", () => deleteItem(itemId));
              }}
            >
              Delete for good
            </button>
            <button type="button" className="btn btn-quiet" data-autofocus onClick={() => setConfirming(false)}>
              Cancel
            </button>
          </div>
        </div>
      </Sheet>
    </section>
  );
}

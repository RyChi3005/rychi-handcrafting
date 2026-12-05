"use client";

import { useSynced } from "../useSynced";
import { saveAlt, translateAlt } from "@/app/actions";
import { changedFields } from "@/lib/changes";
import { mediaUrl } from "@/lib/media";
import type { AdminImage } from "@/lib/types";
import { ActionStatus, useAction } from "../useAction";
import { Badge } from "./Badge";

/** Original vs cutout for the selected photo, and its alt text in both languages. */
export function ImagePreview({ image }: { image: AdminImage }) {
  const [alt, setAlt] = useSynced(image.alt);
  const { pending, message, run } = useAction();
  // Compared with what this form loaded, never with the backend's newer values (see lib/changes).
  const changes = changedFields(
    { alt_en: image.alt.en, alt_vi: image.alt.vi },
    { alt_en: alt.en.trim(), alt_vi: alt.vi.trim() },
  );
  const dirty = Object.keys(changes).length > 0;

  return (
    <div className="mt-4 rounded-2xl border border-line bg-surface p-4">
      <div className="grid gap-4 md:grid-cols-2">
        <figure>
          <figcaption className="mb-2 text-sm font-semibold">Original</figcaption>
          <div className="grid aspect-square place-items-center overflow-hidden rounded-xl bg-canvas">
            <img src={mediaUrl(image, "original.jpg")} alt="Original photo" className="h-full w-full object-contain" />
          </div>
        </figure>
        <figure>
          <figcaption className="mb-2 text-sm font-semibold">Cutout</figcaption>
          <div className="checker grid aspect-square place-items-center overflow-hidden rounded-xl">
            {image.status === "ready" ? (
              <img src={mediaUrl(image, "cutout.png")} alt="Cutout" className="h-full w-full object-contain" />
            ) : (
              <span className="text-sm text-ink-2">No cutout yet ({image.status})</span>
            )}
          </div>
        </figure>
      </div>
      <form
        className="mt-4 grid gap-4 md:grid-cols-2"
        onSubmit={(e) => {
          e.preventDefault();
          run("Alt text saved.", () => saveAlt(image.id, changes));
        }}
      >
        {(["en", "vi"] as const).map((lang) => (
          <div key={lang}>
            <div className="mb-1 flex items-center gap-2">
              <label htmlFor={`alt-${image.id}-${lang}`} className="text-sm font-semibold">
                Alt text ({lang === "en" ? "English" : "Vietnamese"})
              </label>
              <Badge provenance={image.provenance} field={`alt_${lang}`} />
              <button
                type="button"
                className="ml-auto text-sm underline-offset-2 hover:underline disabled:opacity-50"
                disabled={pending || dirty || !alt[lang].trim()}
                title={dirty ? "Save your changes first" : undefined}
                onClick={() =>
                  run(`Alt text updated in ${lang === "en" ? "Vietnamese" : "English"}.`, () =>
                    translateAlt(image.id, lang),
                  )
                }
              >
                Update the other language
              </button>
            </div>
            <textarea
              id={`alt-${image.id}-${lang}`}
              className="field"
              rows={2}
              lang={lang}
              value={alt[lang]}
              onChange={(e) => setAlt({ ...alt, [lang]: e.target.value })}
            />
          </div>
        ))}
        <div className="flex items-center gap-3 md:col-span-2">
          <button type="submit" className="btn btn-secondary btn-sm" disabled={pending || !dirty}>
            Save alt text
          </button>
          <ActionStatus pending={pending} message={message} />
        </div>
      </form>
    </div>
  );
}

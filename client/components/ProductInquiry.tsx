"use client";

import { useCallback, useId, useState } from "react";
import type { ContactChannel } from "@/content/contact";
import { fmt } from "@/lib/format";
import { buildProductInquiry, type ProductInquiryLabels } from "@/lib/inquiry";
import { Icon } from "./Icon";
import { MessageReview, type MessageReviewLabels } from "./MessageReview";
import { Sheet } from "./Sheet";

const MAX_QTY = 20;

type Labels = MessageReviewLabels & {
  quantity: string;
  quantityHelp: string;
  decrease: string;
  increase: string;
  ask: string;
  drawerTitle: string;
  drawerIntro: string;
  question: string;
  questionPlaceholder: string;
  close: string;
  template: ProductInquiryLabels;
};

/** Quantity + "I'd like something like this" + the inquiry drawer. */
export function ProductInquiry({
  name,
  path,
  siteUrl,
  channels,
  labels,
}: {
  name: string;
  /** Locale-prefixed canonical path of this charm, e.g. /en/collections/12-mint-bear */
  path: string;
  siteUrl: string | null;
  channels: ContactChannel[];
  labels: Labels;
}) {
  const [quantity, setQuantity] = useState(1);
  const [question, setQuestion] = useState("");
  const [open, setOpen] = useState(false);
  const [origin, setOrigin] = useState<string | null>(siteUrl);
  const close = useCallback(() => setOpen(false), []);
  const id = useId();

  const message = buildProductInquiry(labels.template, {
    name,
    url: origin ? `${origin}${path}` : null,
    quantity,
    question,
  });

  const clamp = (n: number) => Math.min(MAX_QTY, Math.max(1, Math.round(n) || 1));

  return (
    <div>
      <div>
        <label htmlFor={`${id}-qty`} className="font-semibold">
          {labels.quantity}
        </label>
        <p id={`${id}-qty-help`} className="text-sm text-ink-2">
          {labels.quantityHelp}
        </p>
        <div className="mt-2 inline-flex items-center rounded-full border border-field-line">
          <button
            type="button"
            className="inline-flex size-12 cursor-pointer items-center justify-center rounded-full hover:bg-raised disabled:cursor-not-allowed disabled:opacity-40"
            onClick={() => setQuantity((q) => clamp(q - 1))}
            disabled={quantity <= 1}
            aria-label={labels.decrease}
          >
            <Icon name="minus" size={18} />
          </button>
          <input
            id={`${id}-qty`}
            aria-describedby={`${id}-qty-help`}
            type="number"
            inputMode="numeric"
            min={1}
            max={MAX_QTY}
            value={quantity}
            onChange={(e) => setQuantity(clamp(Number(e.target.value)))}
            className="w-12 [appearance:textfield] bg-transparent text-center text-lg font-semibold tabular-nums outline-none [&::-webkit-inner-spin-button]:appearance-none"
          />
          <button
            type="button"
            className="inline-flex size-12 cursor-pointer items-center justify-center rounded-full hover:bg-raised disabled:cursor-not-allowed disabled:opacity-40"
            onClick={() => setQuantity((q) => clamp(q + 1))}
            disabled={quantity >= MAX_QTY}
            aria-label={labels.increase}
          >
            <Icon name="plus" size={18} />
          </button>
        </div>
      </div>

      <button
        type="button"
        className="btn btn-primary btn-shine mt-7 w-full sm:w-auto sm:px-8"
        aria-haspopup="dialog"
        onClick={() => {
          setOrigin(siteUrl ?? window.location.origin);
          setOpen(true);
        }}
      >
        {labels.ask}
      </button>

      <Sheet open={open} onClose={close} labelledBy={`${id}-title`} describedBy={`${id}-intro`}>
        <div className="flex min-h-full flex-col px-5 pt-5 pb-8 sm:px-7">
          <div className="flex items-start justify-between gap-4">
            <h2 id={`${id}-title`} className="font-display text-3xl">
              {fmt(labels.drawerTitle, { name })}
            </h2>
            <button
              type="button"
              onClick={close}
              data-autofocus
              aria-label={labels.close}
              className="-mt-1 -mr-2 inline-flex size-11 shrink-0 cursor-pointer items-center justify-center rounded-full hover:bg-raised"
            >
              <Icon name="close" size={22} />
            </button>
          </div>
          <p id={`${id}-intro`} className="mt-2 text-ink-2">
            {labels.drawerIntro}
          </p>
          <div className="silver-rule my-6" aria-hidden="true" />

          <div className="flex flex-col gap-6">
            <div role="group" aria-labelledby={`${id}-dqty`}>
              <span id={`${id}-dqty`} className="block font-semibold">
                {labels.quantity}
              </span>
              <div className="mt-2 inline-flex items-center rounded-full border border-field-line">
                <button
                  type="button"
                  className="inline-flex size-11 cursor-pointer items-center justify-center rounded-full hover:bg-raised disabled:opacity-40"
                  onClick={() => setQuantity((q) => clamp(q - 1))}
                  disabled={quantity <= 1}
                  aria-label={labels.decrease}
                >
                  <Icon name="minus" size={16} />
                </button>
                <output aria-live="polite" className="w-10 text-center font-semibold tabular-nums">
                  {quantity}
                </output>
                <button
                  type="button"
                  className="inline-flex size-11 cursor-pointer items-center justify-center rounded-full hover:bg-raised disabled:opacity-40"
                  onClick={() => setQuantity((q) => clamp(q + 1))}
                  disabled={quantity >= MAX_QTY}
                  aria-label={labels.increase}
                >
                  <Icon name="plus" size={16} />
                </button>
              </div>
            </div>
            <div>
              <label htmlFor={`${id}-q`} className="font-semibold">
                {labels.question}
              </label>
              <textarea
                id={`${id}-q`}
                className="field mt-2"
                rows={3}
                maxLength={1000}
                placeholder={labels.questionPlaceholder}
                value={question}
                onChange={(e) => setQuestion(e.target.value)}
              />
            </div>
            <MessageReview
              generated={message}
              subject={fmt(labels.drawerTitle, { name })}
              channels={channels}
              labels={labels}
            />
          </div>
        </div>
      </Sheet>
    </div>
  );
}

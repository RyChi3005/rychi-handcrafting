"use client";

import { useEffect, useRef, type ReactNode } from "react";

type SheetProps = {
  open: boolean;
  onClose: () => void;
  labelledBy: string;
  describedBy?: string;
  side?: "right" | "top";
  children: ReactNode;
  className?: string;
};

/**
 * Accessible slide-out panel built on the native <dialog> element:
 * focus is trapped while open, Escape closes it, a backdrop click closes it,
 * and focus returns to whatever opened it.
 */
export function Sheet({ open, onClose, labelledBy, describedBy, side = "right", children, className = "" }: SheetProps) {
  const ref = useRef<HTMLDialogElement>(null);
  const returnFocus = useRef<HTMLElement | null>(null);

  useEffect(() => {
    const dialog = ref.current;
    if (!dialog) return;
    if (open && !dialog.open) {
      returnFocus.current = document.activeElement as HTMLElement | null;
      dialog.showModal();
      // Start on a meaningful control rather than the scroll container.
      dialog.querySelector<HTMLElement>("[data-autofocus]")?.focus();
    } else if (!open && dialog.open) {
      dialog.close();
    }
  }, [open]);

  useEffect(() => {
    const dialog = ref.current;
    if (!dialog) return;
    const handleClose = () => {
      onClose();
      const target = returnFocus.current;
      if (target && document.contains(target)) requestAnimationFrame(() => target.focus());
    };
    dialog.addEventListener("close", handleClose);
    return () => dialog.removeEventListener("close", handleClose);
  }, [onClose]);

  return (
    <dialog
      ref={ref}
      aria-labelledby={labelledBy}
      aria-describedby={describedBy}
      data-side={side}
      className={`sheet ${className}`}
      onClick={(e) => {
        // A click on the dialog element itself is a click on the backdrop.
        if (e.target === e.currentTarget) ref.current?.close();
      }}
    >
      <div className="sheet-body">{children}</div>
    </dialog>
  );
}

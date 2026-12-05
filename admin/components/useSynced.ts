"use client";

import { useState } from "react";

/**
 * Local editable state that resets to `saved` whenever the saved value changes (after a Server
 * Action refreshes the page), without remounting the component and losing its status message.
 */
export function useSynced<T>(saved: T): [T, (value: T) => void] {
  const key = JSON.stringify(saved);
  const [state, setState] = useState({ key, value: saved });
  if (state.key !== key) {
    const next = { key, value: saved };
    setState(next);
    return [saved, (value) => setState({ key, value })];
  }
  return [state.value, (value) => setState({ key, value })];
}

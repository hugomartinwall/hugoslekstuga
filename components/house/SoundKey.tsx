"use client";

import { useSyncExternalStore } from "react";
import { listening } from "@/lib/house/listening";

/** Switches the sound of the house on and off. It is off until pressed. */
export default function SoundKey() {
  const on = useSyncExternalStore(listening.subscribe, listening.get, listening.never);
  return (
    <button type="button" className="sound" aria-pressed={on} onClick={() => listening.set(!on)}>
      <svg viewBox="0 0 24 24" width="22" height="22" aria-hidden="true">
        <path d="M4 9.5v5h3.6L12 18.6V5.4L7.6 9.5z" fill="currentColor" />
        {on ? (
          <path d="M15 9.2a4 4 0 0 1 0 5.6M17.6 6.6a7.7 7.7 0 0 1 0 10.8" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" />
        ) : (
          <path d="m15.5 9.7 4.6 4.6m0-4.6-4.6 4.6" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" />
        )}
      </svg>
      <span className="sr">Sound</span>
    </button>
  );
}

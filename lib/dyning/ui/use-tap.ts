import { useEffect, useEffectEvent, useRef, type RefObject } from "react";
import { onTap } from "./tap";

/** The same (tap.ts) for a key that is drawn with the page: the chart opens under the free thumb, so what closes it has to hear that thumb while the other one is still down. */
export function useTap<E extends HTMLElement>(act: () => void): RefObject<E | null> {
  const el = useRef<E>(null);
  const press = useEffectEvent(act);
  useEffect(() => (el.current ? onTap(el.current, () => press()) : undefined), []);
  return el;
}

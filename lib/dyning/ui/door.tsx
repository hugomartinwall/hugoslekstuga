/**
 * The front door: the drawn sea with the name standing in it, while the
 * real one is filled behind. The water rises with what has been loaded,
 * and when the world is ready a tap, any key or a little patience lets the
 * picture go. With `failed` it is the same sea without a wave in it, and
 * the way back.
 *
 * It is in the page as the server sends it: a heading over a sky and a sea
 * made of gradients, in the same colours, so there is something to look at
 * before any of this has run.
 */
import Link from "next/link";
import { useEffect, useEffectEvent, useRef, useState } from "react";
import { isTextEntry } from "@/lib/keyboard";
import { FAILED, HOUSE, LOADING, LOADING_LABEL, READY, TAGLINE, TITLE_PARTS, type FailedWhy } from "../content/copy";
import { watchPad } from "../input/pad";
import { createSwells, type Swells } from "./swells";

export type DoorState = "loading" | "ready" | "leaving" | "failed";

/** How long the drawn sea takes to give way to the real one, ms. */
const GOING = 1600;
const GOING_CALM = 260;
/** Nobody has touched anything: it opens by itself after this long, ms. */
const PATIENCE = 6500;
/** Whoever has already knocked waits only for the water to get there. */
const KNOCKED = 700;

/** Keys that are pressed on the way to something else. */
const NOT_ANY = new Set(["Tab", "Shift", "Control", "Alt", "AltGraph", "Meta", "CapsLock", "NumLock", "ScrollLock", "PrintScreen", "ContextMenu", "/"]);

export type DoorProps = {
  state: DoorState;
  /** 0..1. */
  loaded: number;
  why: FailedWhy;
  calm: boolean;
  onOpen(): void;
  onGone(): void;
};

export function Door({ state, loaded, why, calm, onOpen, onGone }: DoorProps) {
  const host = useRef<HTMLDivElement>(null);
  const title = useRef<HTMLHeadingElement>(null);
  const sea = useRef<Swells | null>(null);
  const [drawn, setDrawn] = useState(false);
  const knocked = useRef(false);
  const failed = state === "failed";

  // The picture belongs to this heading: another one, or another wish about motion, and it is made again.
  useEffect(() => {
    const el = host.current;
    if (!el) return;
    const still = calm || failed;
    const s = createSwells(el, { heading: title.current, level: still ? 1 : 0, still, flat: failed, onWord: () => setDrawn(true) });
    sea.current = s;
    return () => {
      sea.current = null;
      setDrawn(false);
      s.destroy();
    };
  }, [calm, failed]);

  const ready = state === "ready";
  useEffect(() => {
    // Always a little ahead of nothing, so that the first thing it does is to rise.
    if (!calm && !failed) sea.current?.setLevel(ready || state === "leaving" ? 1 : 0.06 + 0.86 * loaded);
  }, [loaded, ready, state, calm, failed]);

  const gone = useEffectEvent(onGone);
  const leaving = state === "leaving";
  useEffect(() => {
    if (!leaving) return;
    let here = true;
    void sea.current?.leave(calm ? GOING_CALM : GOING).then(() => here && gone());
    return () => {
      here = false;
    };
  }, [leaving, calm]);

  // ---------- somebody at the door ----------
  const knock = (): void => {
    knocked.current = true;
    if (ready) onOpen();
  };
  const heard = useEffectEvent(knock);
  const patience = useEffectEvent((): void => {
    if (!document.hidden) onOpen();
  });
  useEffect(() => {
    if (failed || leaving) return;
    const key = (e: KeyboardEvent): void => {
      if (e.repeat || e.metaKey || e.ctrlKey || e.altKey || NOT_ANY.has(e.key) || /^F\d+$/.test(e.key) || isTextEntry(e.target)) return;
      e.preventDefault();
      heard();
    };
    window.addEventListener("keydown", key);
    const stopPad = watchPad({ onMove() {}, onPress: () => heard(), onBack: () => heard() });
    return () => {
      window.removeEventListener("keydown", key);
      stopPad();
    };
  }, [failed, leaving]);
  useEffect(() => {
    if (!ready) return;
    const wait = window.setInterval(patience, knocked.current ? KNOCKED : PATIENCE);
    return () => window.clearInterval(wait);
  }, [ready]);

  const step = LOADING[Math.min(LOADING.length - 1, Math.floor(loaded * LOADING.length))];
  return (
    <div ref={host} className="dy-door" data-state={state} onClick={failed ? undefined : knock}>
      <h1 ref={title} className="dy-door-title" data-drawn={drawn || undefined}>
        {failed ? (
          FAILED.title
        ) : (
          <>
            {TITLE_PARTS[0]}
            <wbr />
            {TITLE_PARTS[1]}
          </>
        )}
      </h1>
      {failed ? (
        <div className="dy-door-failed">
          <p role="alert">{FAILED[why]}</p>
          <div className="dy-door-ways">
            <button type="button" className="dy-way" data-main onClick={() => window.location.reload()}>
              {FAILED.again}
            </button>
            <Link href={HOUSE} className="dy-way">
              {FAILED.leave}
            </Link>
          </div>
        </div>
      ) : (
        <>
          <p className="dy-door-tag">
            {TAGLINE.split(/(?<=\.) /).map((line) => (
              <span key={line}>{line} </span>
            ))}
          </p>
          <div className="dy-door-status">
            {ready || leaving ? (
              <button type="button" className="dy-door-go">
                {READY}
              </button>
            ) : (
              <span key={step} className="dy-door-step" aria-hidden="true">
                {step}
              </span>
            )}
          </div>
          {state === "loading" && (
            <div role="progressbar" aria-label={LOADING_LABEL} aria-valuemin={0} aria-valuemax={100} aria-valuenow={Math.round(loaded * 100)} className="dy-sr" />
          )}
        </>
      )}
    </div>
  );
}

/**
 * The front door: the drawn sea with the name standing in it, while the
 * real one is filled behind. The water rises with what has been loaded.
 * There are two ways in, side by side and alike: on the water, where the
 * waves are, and at home, with the town outside. Either can be asked for
 * from the first moment, and the door opens when what is behind it is
 * there. A tap on the sea is the sea, and so is any key. With `failed` it
 * is the same sea without a wave in it, and the way back.
 *
 * It is in the page as the server sends it: a heading over a sky and a sea
 * made of gradients, in the same colours, so there is something to look at
 * before any of this has run.
 */
import Link from "next/link";
import { useEffect, useEffectEvent, useRef, useState, useSyncExternalStore } from "react";
import { isTextEntry } from "@/lib/keyboard";
import { FAILED, HOUSE, LOADING, LOADING_LABEL, SWEEPING, TAGLINE, TITLE_PARTS, WAYS, type FailedWhy } from "../content/copy";
import { watchPad } from "../input/pad";
import { createSwells, type Swells } from "./swells";

/** `walking`: he would rather begin on land, and it opens when his street is there. */
export type DoorState = "loading" | "ready" | "walking" | "leaving" | "failed";
type Way = keyof typeof WAYS;

/** How long the drawn sea takes to give way to the real one, ms. */
const GOING = 1600;
const GOING_CALM = 260;
/** Nobody has touched anything, or so much as moved a mouse: it opens by itself after this long, ms. Whoever is choosing is left to it. */
const PATIENCE = 20000;
/** Whoever has already said which way waits only for the water to get there. */
const KNOCKED = 700;
/** How often it is looked whether he still stands there, ms. It has been longer than `AWAY`: the page was out of sight, or the lid was shut. */
const LOOKS = 250;
const AWAY = 3000;

/** Somebody at the door: when he last showed that he is there, and when it was last looked after him. */
export type Caller = { stirred: number; looked: number };
/** How long he has stood there and done nothing, ms. To be asked every so often while he can see it; whoever comes back has only just come. */
export function stands(who: Caller, now: number): number {
  if (now - who.looked > AWAY) who.stirred = now;
  who.looked = now;
  return now - who.stirred;
}

/** Nothing to listen to: it is true from the moment this page runs, and it is not in what the server sends. */
const never = (): (() => void) => () => {};

/** Keys that are pressed on the way to something else. */
const NOT_ANY = new Set(["Tab", "Shift", "Control", "Alt", "AltGraph", "Meta", "CapsLock", "NumLock", "ScrollLock", "PrintScreen", "ContextMenu", "/"]);
/** And those that go from one way to the other, as they stand on the page. */
const ACROSS: Readonly<Record<string, Way>> = { ArrowLeft: "sea", ArrowUp: "sea", ArrowRight: "town", ArrowDown: "town" };

export type DoorProps = {
  state: DoorState;
  /** 0..1. */
  loaded: number;
  why: FailedWhy;
  calm: boolean;
  onOpen(): void;
  /** Rather in town. */
  onAshore(): void;
  onGone(): void;
};

export function Door({ state, loaded, why, calm, onOpen, onAshore, onGone }: DoorProps) {
  const host = useRef<HTMLDivElement>(null);
  const title = useRef<HTMLHeadingElement>(null);
  const sea = useRef<Swells | null>(null);
  const [drawn, setDrawn] = useState(false);
  /** Which way he has asked for. Until it is all there he may still think again. */
  const [wish, setWish] = useState<Way | null>(null);
  const caller = useRef<Caller>({ stirred: 0, looked: 0 });
  const failed = state === "failed";
  const awake = useSyncExternalStore(never, () => true, () => false);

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
  const loading = state === "loading";
  useEffect(() => {
    // Always a little ahead of nothing, so that the first thing it does is to rise.
    if (!calm && !failed) sea.current?.setLevel(state === "loading" ? 0.06 + 0.86 * loaded : 1);
  }, [loaded, state, calm, failed]);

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
  const enter = (way: Way): void => (way === "town" ? onAshore() : onOpen());
  const ask = (way: Way): void => {
    if (state !== "loading" && state !== "ready") return;
    setWish(way);
    if (ready) enter(way);
  };
  const stand = (way: Way): void => {
    caller.current.stirred = performance.now();
    host.current?.querySelector<HTMLElement>(`[data-way="${way}"]`)?.focus();
  };
  const press = (): void => {
    const on = document.activeElement?.closest<HTMLElement>("[data-way]")?.dataset.way as Way | undefined;
    ask(on ?? wish ?? "sea");
  };
  const heard = useEffectEvent(press);
  const turned = useEffectEvent(stand);
  const patience = useEffectEvent((since: number): void => {
    if (document.hidden) {
      caller.current.looked = 0;
      return;
    }
    const now = performance.now();
    const still = stands(caller.current, now);
    if (wish ? now - since >= KNOCKED : still >= PATIENCE) enter(wish ?? "sea");
  });
  useEffect(() => {
    if (failed || leaving) return;
    const key = (e: KeyboardEvent): void => {
      if (e.repeat || e.metaKey || e.ctrlKey || e.altKey || isTextEntry(e.target)) return;
      if (e.key === "Tab") caller.current.stirred = performance.now();
      if (NOT_ANY.has(e.key) || /^F\d+$/.test(e.key)) return;
      const across = ACROSS[e.key];
      // On one of the two it presses that one, all by itself.
      if (!across && (e.key === "Enter" || e.key === " ") && e.target instanceof Element && e.target.closest("[data-way]")) return;
      e.preventDefault();
      if (across) turned(across);
      else heard();
    };
    window.addEventListener("keydown", key);
    const stopPad = watchPad({ onMove: (dx, dy) => turned(dx + dy < 0 ? "sea" : "town"), onPress: () => heard(), onBack: () => heard() });
    return () => {
      window.removeEventListener("keydown", key);
      stopPad();
    };
  }, [failed, leaving]);
  useEffect(() => {
    if (!ready) return;
    const since = performance.now();
    const wait = window.setInterval(() => patience(since), LOOKS);
    return () => window.clearInterval(wait);
  }, [ready]);

  const step = state === "walking" ? SWEEPING : LOADING[Math.min(LOADING.length - 1, Math.floor(loaded * LOADING.length))];
  return (
    <div ref={host} className="dy-door" data-state={state} onClick={failed ? undefined : () => ask(wish ?? "sea")} onPointerMove={() => void (caller.current.stirred = performance.now())}>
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
          {(loading || state === "walking") && (
            <p key={step} className="dy-door-step" aria-hidden="true">
              {step}
            </p>
          )}
          {(awake || !loading) && (
            <div className="dy-door-in">
              {(["sea", "town"] as const).map((way) => (
                <button
                  key={way}
                  type="button"
                  className="dy-door-way"
                  data-way={way}
                  aria-pressed={wish ? wish === way : undefined}
                  onClick={(e) => {
                    // The whole sea behind them is a key as well.
                    e.stopPropagation();
                    ask(way);
                  }}
                >
                  <i className="dy-mark" aria-hidden="true" />
                  {WAYS[way]}
                </button>
              ))}
            </div>
          )}
          {!awake && (
            // Where nothing of this ever runs, it would fill the sea for ever: after a while the styles bring this up.
            <div className="dy-door-asleep">
              <p>{FAILED.asleep}</p>
              <Link href={HOUSE} className="dy-way">
                {FAILED.leave}
              </Link>
              <noscript>
                <style>{".dy-door-asleep{animation-delay:0s!important}.dy-door-step{display:none!important}"}</style>
              </noscript>
            </div>
          )}
          {loading && (
            <div role="progressbar" aria-label={LOADING_LABEL} aria-valuemin={0} aria-valuemax={100} aria-valuenow={Math.round(loaded * 100)} className="dy-sr" />
          )}
        </>
      )}
    </div>
  );
}

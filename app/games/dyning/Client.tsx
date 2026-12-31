"use client";

import { useRouter } from "next/navigation";
import { useEffect, useEffectEvent, useRef, useState, useSyncExternalStore } from "react";
import { BREAKS } from "@/lib/dyning/content/breaks";
import { CORNER, HOUSE, ROOT_LABEL, type FailedWhy, type HintHands } from "@/lib/dyning/content/copy";
import { browserStorage, createStore } from "@/lib/dyning/save";
import type { BreakId, DyningHandle, DyningView } from "@/lib/dyning/types";
import { Chart, type Island } from "@/lib/dyning/ui/chart";
import { Door, type DoorState } from "@/lib/dyning/ui/door";
import { createHud, type Hud } from "@/lib/dyning/ui/hud";
import { useLinger } from "@/lib/dyning/ui/linger";
import { Pause } from "@/lib/dyning/ui/pause";
import { Wash } from "@/lib/dyning/ui/wash";
import { swallowPresses } from "@/lib/pointer";
import { face } from "./face";
import "./dyning.css";

/**
 * Dyning, the page: a full screen of water with a front door, a few words
 * on it, and two panels.
 *
 * The game itself (lib/dyning/game.ts, and three with it) is fetched once
 * this has mounted, never on the server and never with the first load; the
 * door is what there is to look at meanwhile. What is on the water while
 * it is played is written by lib/dyning/ui/hud.ts, which is told once a
 * frame and has nothing to do with React. React has the door and the
 * panels, and hears from the game only when something changes.
 */

/** What the game last said, and what the page saw at that moment: the hour, and how far the sea had come. */
type Now = { view: DyningView; hands: HintHands; day: number; time: number };

const STILL = "(prefers-reduced-motion: reduce)";
const onStill = (f: () => void): (() => void) => {
  const q = window.matchMedia(STILL);
  q.addEventListener("change", f);
  return () => q.removeEventListener("change", f);
};
const never = (): (() => void) => () => {};

/** How long a panel takes to leave, ms (dyning.css: --dy-go). */
const GO = 340;

const nearest = (x: number, z: number) => BREAKS.reduce((a, b) => (Math.hypot(x - b.x, z - b.z) < Math.hypot(x - a.x, z - a.z) ? b : a));

export default function Client() {
  const water = useRef<HTMLDivElement>(null);
  const game = useRef<DyningHandle | null>(null);
  const hud = useRef<Hud | null>(null);
  const seen = useRef({ day: 0.69, time: 0 });
  const router = useRouter();
  const [now, setNow] = useState<Now | null>(null);
  const [door, setDoor] = useState<DoorState | "gone">("loading");
  const [why, setWhy] = useState<FailedWhy>("broken");
  const [island, setIsland] = useState<Island | null>(null);

  // What was asked for the last time counts from the first moment, before there is a game to ask.
  const still = useSyncExternalStore(onStill, () => window.matchMedia(STILL).matches, () => false);
  const asked = useSyncExternalStore(never, () => createStore(browserStorage()).readMotion(), () => "auto");
  const motion = now?.view.motion ?? asked;
  const calm = motion === "off" || (motion === "auto" && still);

  const leave = useEffectEvent(() => router.push(HOUSE));

  // One effect, and everything it does is undone by its clean-up: StrictMode's mount, clean-up and second
  // mount end with one game, one picture and one set of listeners.
  useEffect(() => {
    const root = water.current;
    // The server's build of this page ends here, and so does not have three in it, not even in a drawer.
    if (typeof window === "undefined" || !root) return;
    const life = new AbortController();
    const html = document.documentElement;
    html.classList.add("game-open");
    // In the old playhouse a mascot lives in the corner: wherever he does, he yields the screen.
    window.dispatchEvent(new CustomEvent("hugoslekstuga:hugo-stage", { detail: { present: true } }));

    // A graphics context that has been given back is not to be had again from the same canvas, so each life has its own.
    const canvas = document.createElement("canvas");
    canvas.setAttribute("aria-hidden", "true");
    root.prepend(canvas);
    // A double tap on a key in the corner is one tap too many for what opens under it.
    const words = createHud(root, {
      onPause() {
        swallowPresses();
        game.current?.pause();
      },
      onMap() {
        swallowPresses();
        game.current?.openMap();
      },
    });
    hud.current = words;

    void (async () => {
      let handle: DyningHandle | null = null;
      let muted: boolean | null = null;
      try {
        const { createDyning } = await import("@/lib/dyning/game");
        if (life.signal.aborted) return;
        handle = await createDyning(root, canvas, {
          signal: life.signal,
          onChange(view) {
            if (life.signal.aborted) return;
            // The key for the sound has no button on the water, and silence says nothing about itself.
            if (view.phase === "play" && muted !== null && muted !== view.muted) words.say(view.muted ? CORNER.hushed : CORNER.heard);
            muted = view.muted;
            setNow({ view, hands: (root.dataset.hands as HintHands | undefined) ?? "keys", ...seen.current });
            // Before it is up the promise says so as well, and why.
            if (view.phase === "failed" && handle) {
              setWhy("lost");
              setDoor("failed");
            }
          },
          onExit: () => leave(),
          onHud(state, frame) {
            seen.current.day = frame.day;
            seen.current.time = frame.time;
            words.frame(state, frame);
          },
          onPhoto: (print) => words.photo(print),
        });
        if (life.signal.aborted) return handle.destroy();
        game.current = handle;
        // Nobody has come in yet: the sea waits behind the door, so that the way down to the water is seen from its beginning.
        handle.pause();
        setDoor("ready");
      } catch (e) {
        if (life.signal.aborted) return;
        setWhy(/WebGL 2/.test(String(e)) ? "noWebgl" : "broken");
        setDoor("failed");
      }
    })();

    return () => {
      life.abort();
      game.current?.destroy();
      game.current = null;
      hud.current = null;
      words.destroy();
      canvas.remove();
      html.classList.remove("game-open");
      window.dispatchEvent(new CustomEvent("hugoslekstuga:hugo-stage", { detail: { present: false } }));
      setDoor("loading");
      setNow(null);
    };
  }, []);

  // The chart's picture is made the first time it is asked for, and kept.
  useEffect(() => () => island?.destroy(), [island]);

  const view = now?.view ?? null;
  const inside = door === "leaving" || door === "gone";
  const paused = door === "gone" && view?.phase === "paused";
  const mapped = door === "gone" && view?.phase === "map";
  const pause = useLinger(paused, GO);
  const map = useLinger(mapped, GO);
  const playing = inside && view?.phase === "play";

  useEffect(() => {
    hud.current?.show(playing);
    // The keys are the game's again: a panel takes them for itself.
    if (playing) water.current?.focus({ preventScroll: true });
  }, [playing]);

  /** Something in a panel was pressed that takes the panel away: the second half of a double tap is not for what is behind it. */
  const act = (f: (g: DyningHandle) => void): void => {
    swallowPresses();
    if (game.current) f(game.current);
  };
  const carry = (id: BreakId): void => act((g) => g.goTo(id));
  const near = view ? nearest(view.here.x, view.here.z) : BREAKS[0];

  return (
    <div className={`dy ${face.variable}`} data-calm={calm || undefined}>
      <div ref={water} className="dy-water" role="application" aria-label={ROOT_LABEL} tabIndex={0} inert={!playing} />
      {pause.here && now && (
        <Pause
          view={now.view}
          hands={now.hands}
          day={now.day}
          near={near.name}
          leaving={pause.leaving}
          onBack={() => act((g) => g.resume())}
          onMap={() => act((g) => g.openMap())}
          onNear={() => carry(near.id)}
          onQuality={(q) => game.current?.setQuality(q)}
          onMotion={(m) => game.current?.setMotion(m)}
          onSound={(on) => game.current?.setMuted(!on)}
          onMusic={(on) => game.current?.setMusic(on)}
          onDay={(d) => game.current?.setDay(d)}
        />
      )}
      {map.here && now && (
        <Chart view={now.view} time={now.time} calm={calm} near={near.id} leaving={map.leaving} island={island} onIsland={setIsland} game={() => game.current} onGo={carry} onClose={() => act((g) => g.resume())} />
      )}
      {door !== "gone" && (
        <Door
          state={door}
          loaded={now?.view.loaded ?? 0}
          why={why}
          calm={calm}
          onOpen={() => {
            setDoor("leaving");
            game.current?.resume();
          }}
          onGone={() => setDoor("gone")}
        />
      )}
      <Wash />
    </div>
  );
}

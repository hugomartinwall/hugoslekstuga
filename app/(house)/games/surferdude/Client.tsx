"use client";

import { useRouter } from "next/navigation";
import { useEffect, useEffectEvent, useRef, useState, useSyncExternalStore } from "react";
import { BREAKS } from "@/lib/dyning/content/breaks";
import { CORNER, HOUSE, ROOT_LABEL, type FailedWhy, type HintHands } from "@/lib/dyning/content/copy";
import type { HandsPrefs } from "@/lib/dyning/input/controls";
import type { Land } from "@/lib/dyning/land/format";
import { browserStorage, createStore } from "@/lib/dyning/save";
import type { DyningHandle, DyningView, HudState, StationId } from "@/lib/dyning/types";
import { Chart, type Island } from "@/lib/dyning/ui/chart";
import { Door, type DoorState } from "@/lib/dyning/ui/door";
import { createHud, type Hud } from "@/lib/dyning/ui/hud";
import { useLinger } from "@/lib/dyning/ui/linger";
import type { Town } from "@/lib/dyning/ui/town";
import { Wash } from "@/lib/dyning/ui/wash";
import { swallowPresses } from "@/lib/pointer";
import { face } from "./face";
import "./dyning.css";
import "@/lib/dyning/input/thumbs.css";

/**
 * Surferdude, the page: a full screen of water with a front door, a few words
 * and a small map on it, and one page behind that: the chart, with what can
 * be set beside it and his phone lying on it.
 *
 * The game itself (lib/dyning/game.ts, and three with it) is fetched once
 * this has mounted, never on the server and never with the first load; the
 * door is what there is to look at meanwhile. What is on the water while
 * it is played is written by lib/dyning/ui/hud.ts, which is told once a
 * frame and has nothing to do with React. React has the door and the
 * chart, and hears from the game only when something changes.
 */

/** What the page saw a moment ago: the hour, how far the sea had come, how much he is talked about, and what somebody wants from him. */
type Seen = { day: number; time: number; stoke: number; errand: NonNullable<HudState["errand"]> | null };
/** What the game last said, and that. */
type Now = Seen & { view: DyningView; hands: HintHands };

const STILL = "(prefers-reduced-motion: reduce)";
const onStill = (f: () => void): (() => void) => {
  const q = window.matchMedia(STILL);
  q.addEventListener("change", f);
  return () => q.removeEventListener("change", f);
};
const never = (): (() => void) => () => {};

/** How long the chart takes to fold up into the corner, ms (dyning.css: --dy-go). */
const GO = 420;

const nearest = (x: number, z: number) => BREAKS.reduce((a, b) => (Math.hypot(x - b.x, z - b.z) < Math.hypot(x - a.x, z - a.z) ? b : a));

export default function Client() {
  const water = useRef<HTMLDivElement>(null);
  const game = useRef<DyningHandle | null>(null);
  const hud = useRef<Hud | null>(null);
  const seen = useRef<Seen>({ day: 0.69, time: 0, stoke: 0, errand: null });
  const router = useRouter();
  const [now, setNow] = useState<Now | null>(null);
  const [door, setDoor] = useState<DoorState | "gone">("loading");
  const [why, setWhy] = useState<FailedWhy>("broken");
  const [island, setIsland] = useState<Island | null>(null);
  // The island as it is built, and how somebody wants the keys and the thumbs: the game has both, from the moment it is there.
  const [land, setLand] = useState<Land | null>(null);
  const [town, setTown] = useState<Town | null>(null);
  const [prefs, setPrefs] = useState<HandsPrefs | null>(null);
  // Nobody but this page turns it on or off, and with the game it is gone.
  const [tuned, setTuned] = useState<StationId | null>(null);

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

    // A graphics context that has been given back is not to be had again from the same canvas, so each life has its own.
    const canvas = document.createElement("canvas");
    canvas.setAttribute("aria-hidden", "true");
    root.prepend(canvas);
    // A double tap on the map in the corner is one tap too many for what opens under it.
    const words = createHud(root, {
      onMap() {
        swallowPresses();
        game.current?.openMap();
      },
      onAgain: () => game.current?.back("flag"),
      at: () => game.current?.promptAt() ?? null,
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
            words.know(view.save, view.life);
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
            seen.current.stoke = state.stoke;
            seen.current.errand = state.errand ?? null;
            return words.frame(state, frame);
          },
          onPhoto: (print) => words.photo(print),
          onSnap: (print, name) => words.snap(print, name),
        });
        if (life.signal.aborted) return handle.destroy();
        game.current = handle;
        words.sea(handle.world);
        words.land(handle.land);
        setLand(handle.land);
        setPrefs(handle.hands());
        // What is built, from above: worked out a little at a time, while he looks at the door or at his first wave.
        void import("@/lib/dyning/ui/town")
          .then(({ createTown }) => createTown(handle!.land, handle!.world, () => life.signal.aborted))
          .then((t) => {
            if (life.signal.aborted) return;
            words.town(t);
            setTown(t);
          })
          // Without it the maps are what they were.
          .catch(() => {});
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
      // Not only the first: the game may have had to take another one (`DyningView.mending`).
      for (const c of root.querySelectorAll(":scope > canvas")) c.remove();
      html.classList.remove("game-open");
      setDoor("loading");
      setNow(null);
      setTuned(null);
    };
  }, []);

  // The chart's picture is made the first time it is asked for, and kept.
  useEffect(() => () => island?.destroy(), [island]);

  const view = now?.view ?? null;
  const inside = door === "leaving" || door === "gone";
  // Held for whatever reason, it is the same page that is there: nobody has to know which key opens which.
  const held = door === "gone" && (view?.phase === "map" || view?.phase === "paused");
  const map = useLinger(held, GO);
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
  const near = view ? nearest(view.here.x, view.here.z) : BREAKS[0];

  return (
    <div className={`dy ${face.variable}`} data-calm={calm || undefined}>
      <div ref={water} className="dy-water" role="application" aria-label={ROOT_LABEL} tabIndex={0} inert={!playing} />
      {map.here && now && prefs && (
        <Chart
          view={now.view}
          hands={now.hands}
          day={now.day}
          time={now.time}
          calm={calm}
          near={near.id}
          stoke={now.stoke}
          errand={now.errand}
          tuned={tuned}
          onTune={(id) => {
            setTuned(id);
            game.current?.radio(id);
          }}
          land={land}
          town={town}
          prefs={prefs}
          leaving={map.leaving}
          island={island}
          onIsland={setIsland}
          game={() => game.current}
          onGo={(id) => act((g) => g.goTo(id))}
          onBack={() => act((g) => g.resume())}
          onQuality={(q) => game.current?.setQuality(q)}
          onMotion={(m) => game.current?.setMotion(m)}
          onSound={(on) => game.current?.setMuted(!on)}
          onMusic={(on) => game.current?.setMusic(on)}
          onDay={(d) => {
            game.current?.setDay(d);
            // The sea stands still meanwhile and tells nobody what time it is: the phone that lies here has it from this.
            seen.current.day = d;
            setNow((n) => n && { ...n, day: d });
          }}
          onPrefer={(h) => {
            setPrefs(h);
            game.current?.prefer(h);
          }}
          onWear={(part, id) => game.current?.wear(part, id)}
          onRide={(id) => game.current?.ride(id)}
        />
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
          onAshore={() => {
            const g = game.current;
            if (!g) return;
            setDoor("walking");
            void g.begin("home").then(() => {
              // Somebody may have gone home meanwhile, or the picture may have: then it is not this door any more.
              if (game.current !== g) return;
              setDoor((d) => (d === "walking" ? "leaving" : d));
              g.resume();
            });
          }}
          onGone={() => setDoor("gone")}
        />
      )}
      <Wash />
    </div>
  );
}

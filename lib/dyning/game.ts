/**
 * Dyning, the running game: hands in, one step of the world, picture and
 * sound out.
 *
 * What is true is decided in sim/ (and only there); render/ and audio/ are
 * told once a frame. This file owns what belongs to a page: loading, the
 * frame loop, pausing, the settings, and taking all of it down again. A
 * Next route comes and goes, twice over under StrictMode, so `destroy`
 * ends with nothing left: no frame, no listener, no GL context, no sound.
 */
import { createAudio } from "./audio/audio";
import { createControls } from "./input/controls";
import { loadAssets } from "./load";
import { createPace, guessTier, pixelsFor } from "./pace";
import { createRig } from "./render/camera";
import { createPhotographer, frameFor, PRINT } from "./render/photo";
import { createStage, type Stage } from "./render/stage";
import { browserStorage, createStore } from "./save";
import { createSea } from "./sea/sea";
import { createGameState } from "./sim/game-state";
import { SOLIDS } from "./content/places";
import type { BreakId, DyningHandle, DyningView, Frame, HudState, RideResult, V3 } from "./types";

export type DyningOptions = {
  onChange(view: DyningView): void;
  onExit(): void;
  /** Once a drawn frame, for the words on the screen. */
  onHud(state: HudState, frame: Frame): void;
  /**
   * A ride is over and somebody took a picture of it: said right after the `onHud` that has its `ride-over`, in the
   * same frame. The canvas (three wide, two high) is not touched again.
   */
  onPhoto?(print: HTMLCanvasElement, ride: RideResult): void;
  /** The page has gone while the world was still loading. */
  signal?: AbortSignal;
};

/** Late on a golden afternoon. */
const OPENS_AT = 0.69;
/** A whole day, s of play. */
const DAY = 1320;

/** The good light lingers and the dark hurries: how long an hour lasts, against the mean. */
function linger(day: number): number {
  const near = (at: number, w: number) => Math.exp(-(((day - at) / w) ** 2));
  return 0.62 + 2.6 * near(0.715, 0.055) + 0.9 * near(0.27, 0.035);
}

function gpuName(gl: WebGLRenderingContext | WebGL2RenderingContext): string {
  try {
    const info = gl.getExtension("WEBGL_debug_renderer_info");
    return String(gl.getParameter(info ? info.UNMASKED_RENDERER_WEBGL : gl.RENDERER));
  } catch {
    return "";
  }
}

export async function createDyning(root: HTMLElement, canvas: HTMLCanvasElement, opts: DyningOptions): Promise<DyningHandle> {
  const store = createStore(browserStorage());
  const coarse = window.matchMedia("(pointer: coarse)").matches;
  const still = window.matchMedia("(prefers-reduced-motion: reduce)");
  const undo: (() => void)[] = [];
  const on = <K extends keyof WindowEventMap>(target: Window | Document | HTMLElement, type: K | string, fn: (e: Event) => void, o?: AddEventListenerOptions): void => {
    target.addEventListener(type, fn, o);
    undo.push(() => target.removeEventListener(type, fn, o));
  };

  let view: DyningView = {
    phase: "loading",
    loaded: 0,
    muted: store.readMuted(),
    music: store.readMusic(),
    motion: store.readMotion(),
    quality: store.readQuality(),
    touch: coarse,
    save: store.readSave(),
    photos: store.readPhotos(),
    here: { x: 0, z: 0, heading: 0 },
  };
  const tell = (part: Partial<DyningView>): void => {
    view = { ...view, ...part };
    opts.onChange(view);
  };
  tell({});

  let gone = false;
  const left = (): boolean => gone || !!opts.signal?.aborted;
  const end = (): void => {
    gone = true;
    for (const f of undo.reverse()) f();
    undo.length = 0;
  };
  const calm = (): boolean => (view.motion === "off" ? true : view.motion === "on" ? false : still.matches);

  // ---------------------------------------------------------------- the world
  let stage: Stage | null = null;
  try {
    const test = document.createElement("canvas").getContext("webgl2");
    if (!test) throw new Error("dyning: this browser has no WebGL 2");
    const pace = createPace(guessTier(gpuName(test), coarse, navigator.hardwareConcurrency || 4));
    test.getExtension("WEBGL_lose_context")?.loseContext();
    if (view.quality !== "auto") pace.fix(view.quality);

    const assets = await loadAssets((k) => {
      if (!left()) tell({ loaded: k * 0.8 });
    }, opts.signal);
    if (left()) throw new Error("dyning: gone");
    const sea = createSea(assets.world);
    const state = createGameState(sea, SOLIDS, store);

    stage = await createStage(
      { canvas, assets, sea, quality: pace.tier, calm, floatAt: state.rules.floatAt, found: state.rules.found },
      (k) => {
        if (!left()) tell({ loaded: 0.8 + k * 0.17 });
      },
    );
    const s = stage;
    undo.push(() => s.dispose());
    if (left()) throw new Error("dyning: gone");

    const audio = createAudio({ world: assets.world, quality: pace.tier });
    undo.push(() => audio.dispose());
    audio.setMuted(view.muted);
    audio.setMusic(view.music);

    // ---------------------------------------------------------------- size
    let w = 1;
    let h = 1;
    /** Behind a panel the picture stands still and is not drawn, except up to here: something about it has changed. */
    let stale = 0;
    const redraw = (): void => {
      stale = performance.now() + 600;
    };
    const fit = (): void => {
      w = Math.max(1, root.clientWidth);
      h = Math.max(1, root.clientHeight);
      s.resize(w, h, pixelsFor(pace.tier, pace.scale, w, h, window.devicePixelRatio));
      redraw();
    };
    fit();
    const watch = new ResizeObserver(fit);
    watch.observe(root);
    undo.push(() => watch.disconnect());

    // ---------------------------------------------------------------- one frame
    const rig = createRig();
    let day = OPENS_AT;
    let last = 0;
    let raf = 0;
    let slow = 1;
    let flash = 0;
    let seenCuts = state.cuts;
    const frame: Frame = {
      time: state.time,
      dt: 0,
      day,
      rider: state.look(),
      wave: state.frameWave(),
      camera: { pos: rig.pos, forward: rig.forward, up: rig.up, fov: rig.fov, under: 0 },
      events: [],
    };
    const shot = { eye: rig.eye, veil: 0, flash: 0 };

    /** Give the sea its moment: under the lip, and at the top of a big jump, time runs a little slower. */
    function pulse(dt: number): number {
      const r = state.rider;
      const deep = r.barrelTime > 0.35 ? r.barrel : 0;
      const high = r.mode === "air" && Math.abs(r.v[1]) < 3.4 && r.modeTime > 0.22 ? 1 : 0;
      const want = 1 - 0.2 * deep - 0.3 * high;
      slow += (want - slow) * (1 - Math.exp(-(want < slow ? 6 : 3.5) * dt));
      return dt * slow;
    }

    /** Read off this moment, and stand the camera in it. */
    function look(dt: number): void {
      const at = state.look();
      if (state.cuts !== seenCuts) {
        seenCuts = state.cuts;
        rig.cut();
        s.cut();
      }
      frame.time = state.time;
      frame.dt = dt;
      frame.day = day;
      frame.rider = at;
      frame.events = state.events;
      const near = frame.wave.lipSize / (4 + frame.wave.lipDistance);
      rig.update({ rider: state.rider, p: at.pos, sea, time: state.time, dt, aspect: w / h, calm: calm(), rumble: Math.max(0, near - 0.25) });
      frame.camera.fov = rig.fov;
      frame.camera.under = rig.under;
    }

    const lens = createPhotographer();
    let print: HTMLCanvasElement | null = null;
    let done: { print: HTMLCanvasElement; ride: RideResult } | null = null;
    /** If this is the moment: one more frame, from the water beside him, drawn first and copied away before the real one. */
    function shoot(dt: number, riding: boolean): void {
      const slow = pace.tier === "low" || pace.scale < 0.8;
      const snap = lens.watch({ rider: state.rider, p: frame.rider.pos, sea, time: state.time, dt, riding, slow });
      if (!snap) return;
      if (!print) {
        print = document.createElement("canvas");
        print.width = pace.tier === "high" ? 1080 : 720;
        print.height = print.width / PRINT;
      }
      const cut = frameFor(snap.fov, canvas.width, canvas.height);
      const still: Frame = { ...frame, dt: 0, events: [], camera: { pos: snap.pos, forward: snap.forward, up: [0, 1, 0], fov: cut.fov, under: 0 } };
      s.draw(still, { eye: [snap.pos[0], snap.pos[2]], veil: 0, flash: 0, still: true });
      const ink = print.getContext("2d");
      if (!ink) return;
      ink.imageSmoothingQuality = "high";
      ink.drawImage(canvas, cut.x, cut.y, cut.w, cut.h, 0, 0, print.width, print.height);
    }

    /** The best there has been on this wave goes up on the wall. Written down in its own time: the sea does not wait. */
    function keep(of: HTMLCanvasElement, id: BreakId): void {
      of.toBlob(
        (blob) => {
          if (!blob || gone) return;
          const reader = new FileReader();
          reader.onload = () => {
            if (!gone) tell({ photos: store.writePhoto(id, String(reader.result)) });
          };
          reader.readAsDataURL(blob);
        },
        "image/jpeg",
        0.82,
      );
    }

    function draw(dt: number): void {
      look(dt);
      const hud = state.hud();
      if (dt > 0) shoot(dt, hud.ride !== null);
      shot.veil = hud.veil;
      shot.flash = flash;
      s.draw(frame, shot);
      opts.onHud(hud, frame);
      if (!done) return;
      const { ride } = done;
      opts.onPhoto?.(done.print, ride);
      if (ride.break && ride.best.includes("score")) keep(done.print, ride.break);
      done = null;
    }

    const tmp: V3 = [0, 0, 0];
    function happen(): void {
      let kept = false;
      for (const e of state.events) {
        const r = state.rider;
        if (e.k === "splash") s.burst("splash", r.p, e.size, r.v);
        else if (e.k === "lip-hit") s.burst("lip", r.p, e.size);
        else if (e.k === "fall") s.burst("fall", r.p, e.size);
        else if (e.k === "float") {
          s.burst("float", state.rules.floatAt(e.index, state.time, tmp), 1);
          flash = 0.35;
        }
        if (e.k === "float" || e.k === "place" || e.k === "ride-over") kept = true;
        if (e.k === "wave-on") {
          lens.reset();
          print = null;
        } else if (e.k === "ride-over" && print) {
          done = { print, ride: e.ride };
          print = null;
        }
      }
      if (kept || state.save !== view.save) tell({ save: state.save });
    }

    const hands = createControls(root, {
      onPause: () => handle.pause(),
      onMap: () => handle.openMap(),
      onBack: () => handle.goTo(null),
      onMute: () => handle.setMuted(!view.muted),
      playing: () => view.phase === "play",
    });
    undo.push(() => hands.detach());

    /** How long the page and the card were busy with the last frame that was asked about, ms. */
    let busy: number | undefined;
    let asking = 0;
    /** Asked only while the pace wants to know: the card is given a flag to raise when it has got this far. */
    function ask(page: number): void {
      const gl = s.renderer.getContext() as WebGL2RenderingContext;
      const from = performance.now();
      const flag = gl.fenceSync(gl.SYNC_GPU_COMMANDS_COMPLETE, 0);
      if (!flag) return;
      gl.flush();
      const see = (): void => {
        const ms = performance.now() - from;
        if (ms < 400 && !gl.isContextLost() && gl.getSyncParameter(flag, gl.SYNC_STATUS) !== gl.SIGNALED) {
          asking = window.setTimeout(see, 1);
          return;
        }
        gl.deleteSync(flag);
        asking = 0;
        busy = Math.max(page, ms);
      };
      asking = window.setTimeout(see, 1);
    }
    undo.push(() => window.clearTimeout(asking));

    function tick(now: number): void {
      raf = requestAnimationFrame(tick);
      const ms = last > 0 ? now - last : 0;
      const playing = view.phase === "play";
      if (!playing) {
        if (now < stale) draw(0);
        return;
      }
      last = now;
      if (ms <= 0) return;
      if (pace.frame(ms, busy)) {
        s.setQuality(pace.tier);
        fit();
      }
      if (!pace.curious) busy = undefined;
      const from = performance.now();
      const real = Math.min(0.1, ms / 1000);
      const dt = pulse(real);
      flash = Math.max(0, flash - real * 1.8);
      day = (day + real / DAY / linger(day)) % 1;
      state.step(hands.read(real), dt);
      frame.wave = state.frameWave();
      happen();
      draw(dt);
      audio.update(frame);
      for (const c of s.cues) audio.play(c);
      if (pace.curious && !asking) ask(performance.now() - from);
    }

    // ---------------------------------------------------------------- what the page can ask
    const wake = (): void => {
      if (view.phase === "play") audio.wake();
    };
    const to = (phase: DyningView["phase"]): void => {
      if (view.phase === phase || gone) return;
      tell({ phase, here: state.here(), save: state.save });
      redraw();
      if (phase === "play") {
        last = 0;
        hands.rest();
        audio.wake();
      }
    };
    let entered = false;
    const handle: DyningHandle = {
      world: assets.world,
      pause() {
        if (view.phase !== "play") return;
        to("paused");
        // The page puts the game on hold before anybody has come in: nothing has opened then.
        if (entered) audio.play({ k: "open" });
      },
      resume() {
        if (view.phase !== "paused" && view.phase !== "map") return;
        to("play");
        audio.play({ k: entered ? "close" : "start" });
        entered = true;
      },
      openMap() {
        if (view.phase !== "play" && view.phase !== "paused") return;
        state.learn("map");
        to("map");
        audio.play({ k: "open" });
      },
      goTo(id: BreakId | null) {
        state.goTo(id);
        to("play");
        audio.play({ k: "press" });
        entered = true;
      },
      setMuted(m) {
        store.writeMuted(m);
        audio.setMuted(m);
        audio.play({ k: "switch", on: !m });
        tell({ muted: m });
      },
      setMusic(m) {
        store.writeMusic(m);
        audio.setMusic(m);
        audio.play({ k: "switch", on: m });
        tell({ music: m });
      },
      setMotion(pref) {
        store.writeMotion(pref);
        audio.play({ k: "press" });
        tell({ motion: pref });
        redraw();
      },
      setQuality(q) {
        store.writeQuality(q);
        audio.play({ k: "press" });
        pace.fix(q === "auto" ? null : q);
        s.setQuality(pace.tier);
        fit();
        tell({ quality: q });
      },
      setDay(d) {
        day = ((d % 1) + 1) % 1;
        redraw();
      },
      touch: hands.touch,
      destroy() {
        if (gone) return;
        cancelAnimationFrame(raf);
        end();
      },
    };
    undo.push(() => cancelAnimationFrame(raf));

    // Sound may only begin inside a press.
    const first = (): void => audio.unlock();
    for (const type of ["pointerdown", "keydown", "touchend"]) on(window, type, first, { passive: true, capture: true });
    on(document, "visibilitychange", () => {
      if (document.hidden) {
        handle.pause();
        audio.sleep();
      } else {
        redraw();
        wake();
      }
    });
    on(canvas, "webglcontextlost", (e) => {
      e.preventDefault();
      cancelAnimationFrame(raf);
      if (!gone) tell({ phase: "failed" });
    });

    // ---------------------------------------------------------------- ready
    if (!calm()) rig.arrive(3.4);
    look(0);
    await s.warm(frame);
    if (left()) throw new Error("dyning: gone");
    draw(0);
    tell({ phase: document.hidden ? "paused" : "play", loaded: 1, here: state.here() });
    raf = requestAnimationFrame(tick);

    if (process.env.NODE_ENV !== "production") {
      const w2 = window as unknown as { __dyning?: unknown };
      // `run` plays on without drawing, for a bench on a slow machine: n steps of 1/60 s with these hands, with or
      // without the photographer.
      const run = (c: { steer: number; lean: number; crouch: boolean }, n: number, photos = false): void => {
        for (let i = 0; i < n; i++) {
          state.step(c, pulse(1 / 60));
          flash = Math.max(0, flash - 1.8 / 60);
          frame.wave = state.frameWave();
          happen();
          look(1 / 60);
          s.follow(frame);
          if (photos) shoot(1 / 60, state.hud().ride !== null);
        }
      };
      w2.__dyning = { state, stage: s, rig, pace, handle, frame, draw, run, stop: () => cancelAnimationFrame(raf) };
      undo.push(() => {
        delete w2.__dyning;
      });
    }
    return handle;
  } catch (e) {
    const quiet = left();
    end();
    if (!quiet) {
      console.error(e);
      view = { ...view, phase: "failed" };
      opts.onChange(view);
    }
    throw e;
  }
}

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
import { noSteps } from "./input/hands";
import { groundFabric, solidWork } from "./land/solid";
import { inPieces } from "./land/noise";
import { surveyWork } from "./land/survey";
import { districts, loadAssets, loadRest, type Assets } from "./load";
import { createBeat, createPace, guessTier, pixelsFor } from "./pace";
import { createRig } from "./render/camera";
import { createPhotographer, frameFor, PRINT } from "./render/photo";
import { probe } from "./render/pictures";
import { createStage, type Stage } from "./render/stage";
import { surfacesFile } from "./render/surfaces";
import { browserStorage, createStore } from "./save";
import { createSea, makeWater } from "./sea/sea";
import { aboard, newLife } from "./sim/afoot";
import { createGameState } from "./sim/game-state";
import { createErrands, type Errands } from "./sim/errands";
import { createMopeds, type Mopeds } from "./sim/moped/yard";
import { wayside } from "./sim/life/board";
import { createPeople } from "./sim/people";
import { SOLIDS } from "./content/places";
import { DAY } from "./content/tune";
import type { BreakId, DyningHandle, DyningView, Frame, HudState, Look, Page, RideEvent, RideResult, Steps, V3 } from "./types";

export type DyningOptions = {
  onChange(view: DyningView): void;
  onExit(): void;
  /** Once a drawn frame, for the words on the screen: and what of them there was to read. */
  onHud(state: HudState, frame: Frame): Page;
  /**
   * A ride is over and somebody took a picture of it: said right after the `onHud` that has its `ride-over`, in the
   * same frame. The canvas (three wide, two high) is not touched again.
   */
  onPhoto?(print: HTMLCanvasElement, ride: RideResult): void;
  /** He has had his picture taken before a view: the same kind of canvas, and what the view is called. */
  onSnap?(print: HTMLCanvasElement, name: string): void;
  /** The page has gone while the world was still loading. */
  signal?: AbortSignal;
};

/** Late on a golden afternoon. */
const OPENS_AT = 0.69;
/** And when it opens on his own porch. */
const WAKES_AT = 0.36;
/** What stands where he is put down gets so long to be laid out before he sees it, s. */
const LAYING = 2.5;
/** And so long his feet do nothing, whatever is held: he would run where he cannot see, and a route's clock goes with his first step. */
const STANDS = noSteps();

/** The good light lingers and the dark hurries: how long an hour lasts, against the mean. */
function linger(day: number): number {
  const near = (at: number, w: number) => Math.exp(-(((day - at) / w) ** 2));
  return 0.62 + 2.6 * near(0.715, 0.055) + 0.9 * near(0.27, 0.035);
}

/** An iPhone with its ringer off plays nothing that has not said it is meant to be heard. */
function loud(): void {
  const session = (navigator as unknown as { audioSession?: { type: string } }).audioSession;
  try {
    if (session) session.type = "playback";
  } catch {
    /* it stays as it was */
  }
}

function gpuName(gl: WebGLRenderingContext | WebGL2RenderingContext): string {
  try {
    const info = gl.getExtension("WEBGL_debug_renderer_info");
    return String(gl.getParameter(info ? info.UNMASKED_RENDERER_WEBGL : gl.RENDERER));
  } catch {
    return "";
  }
}

export async function createDyning(root: HTMLElement, first: HTMLCanvasElement, opts: DyningOptions): Promise<DyningHandle> {
  /** The one that is drawn on: another one after `mend`. */
  let canvas = first;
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
    mode: "surf",
    life: newLife(),
    feed: [],
    mending: false,
  };
  const tell = (part: Partial<DyningView>): void => {
    view = { ...view, ...part };
    opts.onChange(view);
  };
  tell({});

  let gone = false;
  const left = (): boolean => gone || !!opts.signal?.aborted;
  /** For what is still on its way over the line when the page goes. */
  const later = new AbortController();
  const end = (): void => {
    gone = true;
    later.abort();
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
    await probe(test);
    test.getExtension("WEBGL_lose_context")?.loseContext();
    if (left()) throw new Error("dyning: gone");
    if (view.quality !== "auto") pace.fix(view.quality);
    /** A phone in the hand: it has no use for large pictures, and its browser closes a page that takes too much, however well it draws. */
    const phone = coarse && Math.min(screen.width, screen.height) < 500;
    const small = phone || pace.tier === "low";

    const assets = await loadAssets(store.readLife().board, (k) => {
      if (!left()) tell({ loaded: k * 0.8 });
    }, opts.signal, small);
    if (left()) throw new Error("dyning: gone");
    // These stay for good. The rest of the files is let go of when everything is made: so no function further down names `assets`.
    const { world, land } = assets;
    const sea = createSea(world);
    const state = createGameState(sea, SOLIDS, store);
    // Two seconds' work on a phone: in slices, or the loading picture stands still meanwhile.
    const breath = (): Promise<void> => new Promise((r) => setTimeout(r, 0));
    const survey = await inPieces(surveyWork(world), breath);
    if (left()) throw new Error("dyning: gone");
    const solid = await inPieces(solidWork(land, survey.groundAt, groundFabric(survey)), breath);
    if (left()) throw new Error("dyning: gone");

    // Whoever lives here is there from the first moment.
    const people = createPeople(land, { ground: survey.groundAt, solid, sea });
    const crowd = (): number => (pace.tier === "low" ? 24 : 40);
    people.most = crowd();
    /** His board, for those who are out walking: where it lies now. */
    const plank = wayside(state.board());
    /** And some of them want something from him, or have something he may borrow. */
    let errands: Errands | null = null;
    let mopeds: Mopeds | null = null;
    // The mopeds are among the last things to come. Until they are drawn there are none to borrow.
    state.invite((ways) => {
      mopeds = createMopeds(ways, { drawn: false });
      // Whoever is out walking goes round one that was left in his way, and round his board where he has dropped it.
      people.round = [plank, ...mopeds.all];
      return mopeds;
    });
    state.invite((ways) => {
      const seen = (): number => Math.max(0, state.eyes(state.rider.p) || 0);
      errands = createErrands({ ...ways, somebody: (spot) => state.somebody(spot), mouth: people.where, him: () => state.rider.p, seen, book: { read: store.readErrands, write: store.writeErrands } });
      // Whoever runs an errand with him is not at his usual place meanwhile; and who waits for what he brings is.
      people.elsewhere = errands.elsewhere;
      people.awaited = errands.awaited;
      return errands;
    });
    /** Whatever has happened is written down before the page can go. */
    const remember = (): void => {
      state.keep();
      errands?.keep();
    };

    /** Everything that is drawn, on the canvas there is now. */
    const raise = async (from: Assets, step?: (k: number) => void): Promise<Stage> => {
      const made = await createStage({ canvas, assets: from, sea, quality: pace.tier, small, calm, floatAt: state.rules.floatAt, found: state.rules.found }, step);
      try {
        if (left()) throw new Error("dyning: gone");
        made.settle(solid);
        // Asked every frame, not once: they are only there when the land has been handed over, and again after another island has come.
        made.show(state, people.list, {
          get errands() {
            return errands;
          },
          get mopeds() {
            return mopeds;
          },
        });
        made.hang(view.photos);
        return made;
      } catch (e) {
        made.dispose();
        throw e;
      }
    };
    /** Taken away while it was still being made, before anybody listened (`hold`): he has answered a message meanwhile. */
    let early = false;
    canvas.addEventListener("webglcontextlost", () => (early = true), { once: true });
    stage = await raise(assets, (k) => {
      if (!left()) tell({ loaded: 0.8 + k * 0.17 });
    });
    let s = stage;
    undo.push(() => s.dispose());
    state.land(solid);

    const audio = createAudio({ world, quality: pace.tier });
    undo.push(() => audio.dispose());
    audio.setMuted(view.muted);
    audio.setMusic(view.music);
    audio.land(land);
    audio.walls(solid);
    if (state.party) audio.party(true);

    // Nobody is spoken to before one can see him.
    state.eyes = (p) => (s.peopled ? people.near(p) : 0);
    state.somebody = (spot) => s.peopled && people.at(spot);
    // Nor does his board turn up in somebody's feet.
    state.invite(() => ({ step() {}, stands: (q) => s.peopled && people.stands(q) }));
    audio.people({ eyes: state.eyes, where: people.where });
    const folk = { day: OPENS_AT, time: 0, mode: state.mode, man: [0, 0, 0] as V3, speed: 0, yaw: 0, camera: { p: [0, 0, 0] as V3, dir: [0, 0, 1] as V3 }, events: [] as readonly RideEvent[], stoke: 0, party: false };
    /** They live their lives whether he looks or not: told where he is and where his camera is, after both have moved. */
    function live(dt: number, stoke: number): void {
      if (!s.peopled) return;
      const { pos, vel, yaw } = frame.man;
      folk.day = day;
      folk.time = state.time;
      folk.mode = state.mode;
      folk.man = pos;
      folk.speed = Math.hypot(vel[0], vel[2]);
      folk.yaw = yaw;
      folk.camera.p = rig.pos;
      folk.camera.dir = rig.forward;
      folk.events = state.events;
      folk.stoke = stoke;
      folk.party = state.party;
      wayside(frame.board, plank);
      people.step(dt, folk);
      for (const v of people.voices) audio.voice(v.p, v.kind, v.who);
    }
    /** What his feet sound like goes with what is on them. */
    let shod: Look | null = null;

    // ---------------------------------------------------------------- size
    let w = 1;
    let h = 1;
    /** How many dots the screen had to each of the page's own when the size was last seen to. */
    let dots = 1;
    /** Something about the size has changed. It is seen to with the next picture and not before: a canvas that changes its size is black until it is drawn on. */
    let other = false;
    /** Behind a panel the picture stands still and is not drawn, except up to here: something about it has changed. */
    let stale = 0;
    const redraw = (): void => {
      stale = performance.now() + 600;
    };
    const resize = (): void => {
      other = true;
      redraw();
    };
    const fit = (): void => {
      other = false;
      w = Math.max(1, root.clientWidth);
      h = Math.max(1, root.clientHeight);
      dots = window.devicePixelRatio;
      s.resize(w, h, pixelsFor(pace.tier, pace.scale, w, h, dots));
    };
    fit();
    const watch = new ResizeObserver(resize);
    watch.observe(root);
    undo.push(() => watch.disconnect());

    // ---------------------------------------------------------------- one frame
    const rig = createRig();
    // What turns up for him does so outside the picture, and only the camera knows what is in it.
    state.camera = { p: rig.pos, dir: rig.forward };
    let day = OPENS_AT;
    let last = 0;
    let raf = 0;
    let slow = 1;
    let flash = 0;
    let seenCuts = state.cuts;
    /** Carried somewhere on land: how long it still stays dark at the most, s, while the houses there are laid out; and how dark. */
    let laying = 0;
    let shut = 0;
    const frame: Frame = {
      time: state.time,
      dt: 0,
      day,
      rider: state.look(),
      wave: state.frameWave(),
      ...aboard(state.look()),
      camera: { pos: rig.pos, forward: rig.forward, up: rig.up, fov: rig.fov, under: 0 },
      events: [],
    };
    const shot = { eye: rig.eye, veil: 0, flash: 0, fade: 0 };
    /** How far the view was turned by hand since the last frame: the camera takes it once. */
    const turned = { x: 0, y: 0 };

    /**
     * Give the sea its moment: under the lip, and at the top of a big jump, time runs a little slower. On land it never
     * does, a clock may be running, but for one thing: a dive from high up, while the water comes.
     */
    function pulse(dt: number): number {
      const r = state.rider;
      const foot = state.mode === "foot";
      const deep = !foot && r.barrelTime > 0.35 ? r.barrel : 0;
      const high = !foot && r.mode === "air" && Math.abs(r.v[1]) < 3.4 && r.modeTime > 0.22 ? 1 : 0;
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
        if (state.mode === "foot") laying = LAYING;
      }
      frame.time = state.time;
      frame.dt = dt;
      frame.day = day;
      frame.rider = at;
      frame.mode = state.mode;
      frame.man = state.man();
      frame.board = state.board();
      frame.events = state.events;
      const near = frame.wave.lipSize / (4 + frame.wave.lipDistance);
      rig.update({
        rider: state.rider,
        p: at.pos,
        sea,
        time: state.time,
        dt,
        aspect: w / h,
        calm: calm(),
        rumble: Math.max(0, near - 0.25),
        mode: state.mode,
        man: frame.man,
        solid,
        look: turned,
      });
      turned.x = turned.y = 0;
      shot.fade = rig.fade;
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
            if (gone) return;
            tell({ photos: store.writePhoto(id, String(reader.result)) });
            s.hang(view.photos);
          };
          reader.readAsDataURL(blob);
        },
        "image/jpeg",
        0.82,
      );
    }

    /** He has had his picture taken: from behind the photographer's back, with him in front of what he came up here to see. */
    let pose: { p: V3; yaw: number; name: string } | null = null;
    function portrait(): void {
      if (!pose) return;
      const { p, yaw, name } = pose;
      pose = null;
      const of = document.createElement("canvas");
      of.width = pace.tier === "high" ? 1080 : 720;
      of.height = of.width / PRINT;
      const ink = of.getContext("2d");
      if (!ink) return;
      // The view lies the way the spot faces. He stands to one side of it, the camera a little below his eyes.
      const f: V3 = [Math.sin(yaw), 0, Math.cos(yaw)];
      const at: V3 = [p[0] - f[0] * 3.1 - f[2] * 0.85, p[1] + 1.5, p[2] - f[2] * 3.1 + f[0] * 0.85];
      const floor = solid.ground(at[0], at[2]) + 0.5;
      if (at[1] < floor) at[1] = floor;
      const cut = frameFor(46, canvas.width, canvas.height);
      const eye: Frame = { ...frame, dt: 0, events: [], camera: { pos: at, forward: [f[0], -0.05, f[2]], up: [0, 1, 0], fov: cut.fov, under: 0 } };
      s.draw(eye, { eye: [at[0], at[2]], veil: 0, flash: 0, still: true });
      ink.imageSmoothingQuality = "high";
      ink.drawImage(canvas, cut.x, cut.y, cut.w, cut.h, 0, 0, of.width, of.height);
      flash = 0.6;
      opts.onSnap?.(of, name);
    }

    function draw(dt: number): void {
      // A window that is carried over to another screen keeps its size, and nobody tells of it.
      if (other || window.devicePixelRatio !== dots) fit();
      look(dt);
      const hud = { ...state.hud(), errand: errands?.line ?? null };
      if (dt > 0) live(dt, hud.stoke);
      s.dressed(state.outfit, frame.board.id);
      if (dt > 0) shoot(dt, hud.ride !== null);
      portrait();
      if (laying > 0) {
        laying = s.ready(frame.man.pos) ? 0 : laying - dt;
        shut = 1;
      } else shut = Math.max(0, shut - dt / 0.5);
      shot.veil = Math.max(hud.veil, shut);
      shot.flash = flash;
      s.draw(frame, shot);
      state.page = opts.onHud(hud, frame);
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
        if (e.k === "plunge") splashed(Math.min(1.5, 0.25 + e.height * 0.09), -1.4 * e.height);
        else if (e.k === "stroke" && !e.under) splashed(0.12, 0);
        else if ((e.k === "step" || e.k === "touch-down") && e.on === "water") splashed(e.k === "step" ? 0.1 : 0.3, 0);
        else if (e.k === "use" && e.what === "photo") pose = { p: e.pos, yaw: state.man().yaw, name: e.note ?? "" };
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
      if (kept || state.save !== view.save || state.life !== view.life || state.feed !== view.feed || state.mode !== view.mode)
        tell({ save: state.save, life: state.life, feed: state.feed, mode: state.mode });
    }
    const wet = makeWater();
    /** Water thrown up where he is, on his feet or off them. */
    function splashed(size: number, down: number): void {
      const { pos, vel } = state.man();
      s.burst("splash", [pos[0], sea.at(pos[0], pos[2], state.time, wet).y, pos[2]], size, [vel[0], down || vel[1], vel[2]]);
    }

    const hands = createControls(root, {
      onPause: () => handle.pause(),
      onMap: () => handle.openMap(),
      onBack: (way) => handle.back(way),
      onMute: () => handle.setMuted(!view.muted),
      playing: () => view.phase === "play",
      mode: () => state.mode,
      onLook: () => state.learn("look"),
    });
    undo.push(() => hands.detach());
    hands.prefer(store.readHands());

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

    const beat = createBeat();
    function tick(now: number): void {
      raf = requestAnimationFrame(tick);
      if (!beat.due(now)) return;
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
        people.most = crowd();
        resize();
      }
      if (!pace.curious) busy = undefined;
      const from = performance.now();
      const real = Math.min(0.1, ms / 1000);
      const dt = pulse(real);
      flash = Math.max(0, flash - real * 1.8);
      day = (day + real / DAY / linger(day)) % 1;
      const did = hands.read(real);
      turned.x += did.foot.lookX;
      turned.y += did.foot.lookY;
      state.day = day;
      state.step(laying > 0 ? { surf: did.surf, foot: STANDS } : did, rig.yaw, dt);
      // He has slept in a hammock. It is dark just then.
      if (state.slept !== null) day = state.slept;
      frame.wave = state.frameWave();
      happen();
      draw(dt);
      if (state.outfit !== shod) audio.wear((shod = state.outfit));
      const q = mopeds?.his?.look(mopeds.between());
      audio.moped(q ? { p: q.p, revs: q.revs, gas: q.gas, speed: Math.abs(q.speed), on: q.on } : null);
      if (errands) audio.errands(errands);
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
      tell({ phase, here: state.here(), save: state.save, life: state.life, feed: state.feed, mode: state.mode });
      remember();
      redraw();
      if (phase === "play") {
        last = 0;
        hands.rest();
        // Coming back to the page wakes it, if it is behind another one just now.
        if (!document.hidden) audio.wake();
      }
    };
    let entered = false;
    /** He wants to go on, and there is nothing to see yet (see `mend`). */
    let wanting = false;
    /** The board that came with the first load. */
    let came = assets.board.id;
    const away = districts(assets.far);
    /** How it all looks from two metres away: there is time until somebody has ridden a wave and walked up the beach. */
    let coming: AbortController | null = null;
    undo.push(() => coming?.abort());
    const furnish = (): void => {
      coming?.abort();
      const { signal } = (coming = new AbortController());
      const reach = coarse || pace.tier === "low" ? 240 : Infinity;
      void loadRest({ at: () => state.here(), his: came, away, reach, small, surfaces: surfacesFile(small ? "low" : pace.tier) }, s.rest, signal);
    };
    const handle: DyningHandle = {
      world,
      pause() {
        if (view.phase !== "play") return;
        to("paused");
        // The page puts the game on hold before anybody has come in: nothing has opened then.
        if (entered) audio.play({ k: "open" });
      },
      resume() {
        if (view.phase !== "paused" && view.phase !== "map") return;
        wanting = view.mending;
        if (wanting) return;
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
      goTo(id: BreakId | "home" | "shop" | null) {
        // Whoever picks a place has found the map, also when he came to it by the key for a pause.
        if (id) state.learn("map");
        state.goTo(id);
        wanting = view.mending;
        if (wanting) return;
        to("play");
        audio.play({ k: "press" });
        entered = true;
      },
      back(way) {
        // Only while it is played: from the pause and the map one goes somewhere by its name.
        if (view.phase === "play" && state.back(way)) audio.play({ k: "press" });
      },
      async begin(id) {
        // It is morning when somebody walks out of his own door. What happens to him there waits until this one has opened.
        day = WAKES_AT;
        state.day = day;
        state.begin(id);
        // On a slow line it opens before his street is up: then it stands a little way off, and comes.
        const until = performance.now() + 9000;
        do {
          redraw();
          await new Promise((r) => setTimeout(r, 50));
        } while (!left() && performance.now() < until && !s.ready(state.man().pos));
      },
      setMuted(m) {
        // Somebody who asks for sound with their own hand wants to hear it, ringer or no ringer.
        if (!m) loud();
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
        people.most = crowd();
        resize();
        tell({ quality: q });
      },
      setDay(d) {
        day = ((d % 1) + 1) % 1;
        redraw();
      },
      wear(part, id) {
        audio.play({ k: "press" });
        state.wear(part, id);
        tell({ life: state.life });
        redraw();
      },
      ride(id) {
        audio.play({ k: "press" });
        state.ride(id);
        tell({ life: state.life });
        redraw();
      },
      land,
      forecast: () => state.forecast(),
      promptAt: () => state.promptAt,
      radio: (station) => audio.radio(station),
      onAir: () => audio.onAir,
      hands: () => store.readHands(),
      prefer(h) {
        store.writeHands(h);
        hands.prefer(h);
      },
      touch: hands.touch,
      destroy() {
        if (gone) return;
        remember();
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
        remember();
        handle.pause();
        audio.sleep();
      } else {
        state.meet();
        tell({ life: state.life });
        redraw();
        wake();
      }
    });
    on(window, "pagehide", remember);
    /**
     * A phone takes the picture away from a page nobody looks at: somebody answers a message, comes back, and there is
     * nothing to draw on any more. Everything that is true is still here, so only what is drawn is made again, on a canvas
     * of its own, behind the page he paused on. Twice in a short while and it is not that: then the page says so.
     */
    let losses = 0;
    let lostAt = -Infinity;
    let hurt = false;
    async function mend(): Promise<void> {
      // Nor while the first one is being made: whoever makes it looks for himself, at the end of this file.
      if (gone || !hurt || view.mending || view.phase === "loading" || document.hidden) return;
      tell({ mending: true });
      try {
        // A phone that has just been taken out of a pocket may have no line yet.
        const again = await loadAssets(state.life.board, () => {}, later.signal, small, 7);
        if (gone) return;
        came = again.board.id;
        s.dispose();
        const fresh = canvas.cloneNode(false) as HTMLCanvasElement;
        canvas.replaceWith(fresh);
        canvas = fresh;
        hold();
        // The sea and the ground are the ones he is on: what is worked out from them is kept with them.
        s = await raise({ ...again, world, land });
        fit();
        look(0);
        await s.warm(frame);
        if (gone) return;
        // Taken away once more while it was being made: from the beginning, in a moment.
        if (s.renderer.getContext().isContextLost()) {
          tell({ mending: false });
          window.setTimeout(() => void mend(), 900);
          return;
        }
        hurt = false;
        tell({ mending: false });
        redraw();
        raf = requestAnimationFrame(tick);
        furnish();
        if (wanting) handle.resume();
      } catch (e) {
        if (gone) return;
        console.error(e);
        tell({ phase: "failed", mending: false });
      }
    }
    /** Listen for it on the canvas there is now, and no longer on the one before. */
    let deaf = (): void => {};
    undo.push(() => deaf());
    function hold(): void {
      deaf();
      const on = canvas;
      const lost = (e: Event): void => {
        if (gone || on !== canvas) return;
        e.preventDefault();
        cancelAnimationFrame(raf);
        window.clearTimeout(asking);
        asking = 0;
        const now = performance.now();
        losses = now - lostAt > 20_000 ? 1 : losses + 1;
        lostAt = now;
        hurt = true;
        // What takes a picture away is most often want of room: nothing more is brought here for this one.
        coming?.abort();
        if (losses > 2) return tell({ phase: "failed" });
        handle.pause();
        // A moment first: what took it may be taking more.
        window.setTimeout(() => void mend(), 900);
      };
      on.addEventListener("webglcontextlost", lost);
      deaf = () => on.removeEventListener("webglcontextlost", lost);
    }
    hold();
    on(document, "visibilitychange", () => window.setTimeout(() => void mend(), 900));

    // ---------------------------------------------------------------- ready
    if (!calm()) rig.arrive(4.2);
    look(0);
    await s.warm(frame);
    if (left()) throw new Error("dyning: gone");
    draw(0);
    if (early) hurt = true;
    tell({ phase: document.hidden || hurt ? "paused" : "play", loaded: 1, here: state.here(), life: state.life, feed: state.feed, mode: state.mode });
    if (hurt) void mend();
    else {
      raf = requestAnimationFrame(tick);
      furnish();
    }

    if (process.env.NODE_ENV !== "production") {
      const w2 = window as unknown as { __dyning?: unknown };
      // `run` plays on without drawing, for a bench on a slow machine: n steps of 1/60 s with these hands, with or
      // without the photographer.
      const run = (c: { steer: number; lean: number; crouch: boolean }, n: number, photos = false, feet: Partial<Steps> = {}): void => {
        // Nobody looks: what is said meanwhile counts as read.
        state.page = null;
        const hold = { x: 0, y: 0, lookX: 0, lookY: 0, run: false, jump: false, down: false, act: false, board: false, ...feet };
        for (let i = 0; i < n; i++) {
          turned.x += hold.lookX;
          turned.y += hold.lookY;
          state.day = day;
          state.step({ surf: c, foot: hold }, rig.yaw, pulse(1 / 60));
          if (state.slept !== null) day = state.slept;
          flash = Math.max(0, flash - 1.8 / 60);
          frame.wave = state.frameWave();
          happen();
          look(1 / 60);
          s.follow(frame);
          if (photos) shoot(1 / 60, state.hud().ride !== null);
        }
      };
      w2.__dyning = {
        state,
        // Asked each time: after a lost picture it is another one, and nobody should hold on to the one before.
        get stage() {
          return s;
        },
        rig, pace, handle, frame, draw, run, stop: () => cancelAnimationFrame(raf),
      };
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

/**
 * His feet and hands on the island.
 *
 * A step is two sounds, a heel and a sole, each taken from its own set of
 * recordings of that ground, never the one that was used last, and never
 * twice at quite the same speed. Slowly walked they are apart; at a run
 * they fall together. Under them lies the soft pat of a bare foot, or the
 * edge of a shoe, and out of the sea a little water is pressed out of
 * each step until he is dry.
 *
 * What lasts (a slide, a wheel on a wire, a long run's breath) follows
 * the pose from frame to frame instead.
 */
import type { Nearby } from "./ashore";
import type { CutName } from "./cuts";
import type { Doing } from "./ground";
import { five } from "./scale";
import type { Voices } from "./voices";
import { smooth01 } from "../sea/sea";
import type { Fabric } from "../land/format";
import type { Frame, WalkEvent } from "../types";

type Under = Fabric | "water";
type FeetCut = CutName<"feet">;
type NearCut = CutName<"near">;

/** How loud each ground is under the same foot, against the others. The pieces themselves were all packed equally loud. */
const LOUD: Record<Under, number> = { stone: 0.84, wood: 0.98, metal: 0.92, sand: 0.66, earth: 0.76, cloth: 0.62, leaf: 0.76, tile: 0.9, plaster: 0.82, glass: 0.82, water: 1 };
/** How much of what is heard is the ground and how much is his skin on it: there is no pat on sand. */
const SKIN: Record<Under, number> = { stone: 0.95, wood: 0.7, metal: 0.55, sand: 0.12, earth: 0.4, cloth: 0.4, leaf: 0.18, tile: 0.75, plaster: 0.85, glass: 0.75, water: 0 };
/** What a bare foot leaves of the top of each ground, Hz, walking; a run brings some of it back. A plate, a roof tile and a pane ring whoever steps on them; stone and plaster are as dull as the foot. */
const BARE: Record<Under, number> = { stone: 3400, wood: 3400, metal: 7600, sand: 12000, earth: 5200, cloth: 4600, leaf: 12000, tile: 7400, plaster: 2400, glass: 8400, water: 12000 };
/** All of it against the sea, which never stops: walking he is just over it, at a run well over it. */
const FOOT = 1.7;
/** How a slide sounds on it: how bright (Hz) and how loud. */
const DRAG: Record<Under, readonly [hz: number, vol: number]> = {
  stone: [2300, 0.6],
  wood: [1100, 0.5],
  metal: [3400, 0.55],
  sand: [3000, 0.75],
  earth: [1500, 0.7],
  cloth: [900, 0.4],
  leaf: [3600, 0.65],
  tile: [2700, 0.5],
  plaster: [1900, 0.6],
  glass: [4200, 0.35],
  water: [1500, 0],
};
const HANDS: Record<Fabric, "stone" | "wood" | "metal" | null> = { stone: "stone", tile: "stone", plaster: "stone", glass: "stone", earth: "stone", sand: null, wood: "wood", leaf: "wood", metal: "metal", cloth: null };

export type Feet = {
  play(e: WalkEvent, f: Frame, n: Nearby, shoes: string | null): void;
  /** What lasts, this frame. `out` is filled in and returned. */
  stand(f: Frame, n: Nearby, now: number, out: Doing): Doing;
  /** What he stood on last. */
  readonly under: Under;
};

export function createFeet(v: Voices, rand: () => number): Feet {
  /** The last two of each kind: those are not used again just yet. */
  const used = new Map<string, number[]>();
  function another(kind: string, of: number): number {
    const last = used.get(kind) ?? [];
    let n = 1 + Math.floor(rand() * of);
    for (let i = 0; i < of && last.includes(n); i++) n = (n % of) + 1;
    used.set(kind, [n, ...last].slice(0, Math.min(3, of - 1)));
    return n;
  }
  const heel = (on: Under): FeetCut => `${on}-${another(on, 8)}` as FeetCut;
  const sole = (on: Under): FeetCut => `${on}-t${another(`${on}-t`, 5)}` as FeetCut;
  const near = (kind: string, of: number): NearCut => `${kind}-${another(kind, of)}` as NearCut;
  const about = (v0: number, by: number): number => v0 * (1 + (rand() - 0.5) * 2 * by);

  let under: Under = "sand";
  let breathAt = 0;
  let breathIn = true;
  let creakAt = 0;
  let still = 0;

  function step(on: Under, foot: number, hard: number, wet: number, shoes: string | null): void {
    const h = Math.min(1, Math.max(0.05, hard));
    under = on;
    // A jogger is louder than a walker, a sprinter not much louder than that.
    const vol = FOOT * LOUD[on] * (0.42 + 0.63 * Math.pow(h, 0.7)) * about(1, 0.13);
    const pan = foot * 0.09;
    const rate = about(0.96 + 0.09 * h, 0.045);
    // Heel, then sole. The faster, the closer; at a full run he is up on his toes and there is only one of them.
    const gap = 0.145 * Math.pow(1 - h, 1.2) + 0.018;
    if (on === "water") {
      v.piece("feet", heel(on), { vol, rate: about(0.95, 0.09), pan });
      if (h < 0.75) v.piece("feet", sole(on), { vol: vol * 0.45, rate: about(1.05, 0.1), pan: pan * 1.6, at: gap + 0.11 });
      return;
    }
    const barefoot = shoes === null;
    const flip = shoes === "flipflops";
    const hz = barefoot ? BARE[on] * (0.75 + 1.1 * h) : flip ? 5200 : 7000 + 5000 * h;
    const skin = SKIN[on];
    const share = barefoot ? 1 - 0.3 * skin : 1;
    v.piece("feet", heel(on), { vol: vol * share, rate, pan, hz });
    v.piece("feet", sole(on), { vol: vol * share * (0.5 - 0.12 * h), rate: about(rate * 1.03, 0.05), pan, hz: hz * 1.25, at: gap });
    if (barefoot && skin > 0.15) v.piece("feet", `bare-${another("bare", 8)}` as FeetCut, { vol: vol * skin * 0.6, rate: about(0.97, 0.07), pan, at: 0.004 });
    // A flip-flop comes after: it slaps his heel as he lifts it.
    if (flip) v.piece("near", near("hand-stone", 3), { vol: vol * 0.3, rate: about(1.55, 0.08), pan, at: gap + 0.13 - 0.05 * h, hz: 3200 });
    if (wet > 0.12 && skin > 0.3) v.piece("feet", `wet-${another("wet", 5)}` as FeetCut, { vol: vol * 0.45 * wet, rate: about(0.9, 0.12), pan, at: 0.012 });
    // His shorts and his shirt go with him when he runs.
    if (h > 0.5 && rand() < 0.5) v.piece("near", near("cloth", 4), { vol: 0.12 + 0.12 * h, rate: about(1.12, 0.12), pan: -pan, at: gap });
  }

  /** Both feet at once, as hard as so many metres a second. */
  function down(on: Under, hard: number, rolled: boolean, wet: number, shoes: string | null): void {
    under = on;
    const s = smooth01(1.5, 14, hard);
    if (on === "water") {
      const big = hard > 6;
      if (!v.cut(big ? "splash-5" : "splash-4", { vol: 0.45 + 0.8 * s, rate: about(1, 0.06), bus: "wet" })) v.piece("feet", heel(on), { vol: 1.2 });
      v.piece("feet", heel(on), { vol: 0.9, rate: 0.85 });
      return;
    }
    const barefoot = shoes === null;
    const hz = barefoot ? BARE[on] * (1 + 1.6 * s) : 12000;
    const vol = LOUD[on] * (1.1 + 1.1 * s);
    const apart = 0.008 + 0.016 * rand();
    v.piece("feet", heel(on), { vol, rate: about(0.92, 0.04), pan: -0.1, hz });
    v.piece("feet", heel(on), { vol: vol * 0.8, rate: about(0.97, 0.04), pan: 0.1, hz, at: apart });
    if (barefoot && SKIN[on] > 0.15) v.piece("feet", `bare-${another("bare", 8)}` as FeetCut, { vol: vol * SKIN[on], rate: about(0.86, 0.05) });
    // The rest of him comes after his feet. Soft ground takes some of that.
    const give = on === "sand" || on === "cloth" || on === "leaf" ? 0.7 : 1;
    if (hard > 3.4) v.piece("near", near("thud", 3), { vol: (0.24 + 0.95 * s) * (rolled ? 0.65 : 1), rate: about(give < 1 ? 0.85 : 1, 0.05), at: 0.01 });
    if (wet > 0.12) v.piece("feet", `wet-${another("wet", 5)}` as FeetCut, { vol: 0.6 * wet, rate: about(0.8, 0.1) });
    if (rolled) v.piece("near", near("roll", 2), { vol: 0.6 + 0.4 * s, rate: about(1.03, 0.04), at: 0.05 });
    else if (hard > 5) v.piece("near", near("cloth", 4), { vol: 0.35 + 0.4 * s, rate: about(1, 0.08), at: 0.03 });
    // It knocks the air out of him, a little: no voice, only breath.
    if (hard > 7.5) v.piece("near", near("out", 3), { vol: 0.6 + 0.7 * smooth01(7.5, 14, hard), rate: about(1.12, 0.05), at: rolled ? 0.42 : 0.09 });
  }

  return {
    get under() {
      return under;
    },

    play(e, f, n, shoes) {
      const wet = Math.min(1, Math.max(0, f.man.pose.wet || 0));
      switch (e.k) {
        case "step":
          // From 0 to 1 it is a share of his fastest; if it ever comes in metres a second it is made one.
          step(e.on, e.foot, e.hard > 1.5 ? e.hard / 8.2 : e.hard, wet, shoes);
          return;
        case "leap": {
          under = e.on;
          const barefoot = shoes === null;
          v.piece("feet", sole(e.on), { vol: LOUD[e.on] * 1.5, rate: about(0.95, 0.05), hz: barefoot ? BARE[e.on] * 1.6 : 12000 });
          v.piece("near", near("cloth", 4), { vol: e.wall ? 0.5 : 0.4, rate: about(1.1, 0.08), at: 0.02 });
          if (e.wall) v.piece("feet", heel(e.on), { vol: LOUD[e.on] * 1.1, rate: 0.95, hz: barefoot ? BARE[e.on] * 1.5 : 12000 });
          return;
        }
        case "touch-down":
          down(e.on, e.hard, e.rolled, wet, shoes);
          return;
        case "hand": {
          const h = smooth01(0.4, 9, e.hard);
          const kind = HANDS[e.on];
          const vol = 0.5 + 0.7 * h;
          if (kind) v.piece("near", near(`hand-${kind}`, 3), { vol, rate: about(e.on === "glass" ? 1.15 : 1, 0.06), pan: 0.15 * (rand() - 0.5) });
          else v.piece("near", near("cloth", 4), { vol: vol * 0.8, rate: about(1.15, 0.08) });
          if (h > 0.5) v.piece("near", near("cloth", 4), { vol: 0.3 * h, rate: about(1, 0.08), at: 0.05 });
          return;
        }
        case "bounce": {
          // Tight canvas: a drum that swallows its own beat, and the flap of it after.
          const h = smooth01(2, 14, e.hard);
          v.piece("near", near("thud", 3), { vol: 0.5 + 0.5 * h, rate: about(1.35, 0.05), hz: 900 });
          v.piece("feet", heel("cloth"), { vol: 0.8, rate: about(0.75, 0.05) });
          if (!v.piece("far", "flap-3", { vol: 0.5 + 0.4 * h, rate: about(1.1, 0.06), at: 0.05, bus: "land" })) v.piece("near", near("cloth", 4), { vol: 0.6, rate: 0.7, at: 0.05 });
          return;
        }
        case "line-on":
          if (e.line === "rope" || e.line === "swing") {
            v.piece("near", near("rope", 3), { vol: 0.8, rate: about(0.8, 0.08), at: 0.03 });
            v.piece("near", near("cloth", 4), { vol: 0.45, rate: about(1.1, 0.08) });
          } else {
            v.piece("near", near("hand-metal", 3), { vol: e.line === "zip" ? 0.8 : 0.6, rate: about(1, 0.06) });
            if (e.line === "zip") v.piece("near", near("hand-metal", 3), { vol: 0.4, rate: about(1.4, 0.06), at: 0.08 });
          }
          return;
        case "line-off":
          v.piece("near", near("cloth", 4), { vol: 0.4, rate: about(1.1, 0.08) });
          if (e.speed > 5) v.cut("whoosh-1", { vol: 0.5 * smooth01(4, 15, e.speed), rate: about(1.15, 0.06), bus: "land" });
          return;
        case "slide":
          under = e.on;
          v.piece("feet", heel(e.on), { vol: LOUD[e.on] * 1.3, rate: 0.9 });
          v.piece("near", near("cloth", 4), { vol: 0.5, rate: about(0.9, 0.08) });
          return;
        case "tumble": {
          const h = smooth01(4, 20, e.hard);
          v.piece("near", "fall-1", { vol: 0.7 + 0.5 * h, rate: about(1, 0.05) });
          v.piece("near", near("thud", 3), { vol: 0.5 + 0.5 * h, rate: 0.9 });
          v.piece("near", "gasp-1", { vol: 0.35 + 0.35 * h, rate: about(1, 0.05), at: 0.12 });
          return;
        }
        case "plunge": {
          // Straight and narrow it is a rip in the water and a deep breath of bubbles. Flat, it is a slap one feels.
          const tall = smooth01(1.5, 20, e.height);
          const clean = e.score > 0 ? smooth01(3, 9.3, e.score) : 0.25 * (1 - tall);
          const had = v.cut("splash-4", { vol: (0.4 + 0.5 * tall) * (0.62 - 0.22 * clean), rate: 1.05 + 0.45 * clean, type: "highpass", hz: 260 + 1100 * clean, bus: "wet" });
          if (clean < 0.75) {
            v.piece("near", "slap-1", { vol: (0.8 + 0.8 * tall) * (1 - clean), rate: about(0.92, 0.05) });
            v.cut(tall > 0.4 ? "splash-6" : "splash-5", { vol: (0.35 + 0.6 * tall) * (1 - 0.8 * clean), rate: about(1, 0.05), bus: "wet" });
          }
          if (!had) v.piece("feet", heel("water"), { vol: 1.4, rate: 0.8 });
          v.tone({ hz: [120 + 50 * (1 - tall), 46], vol: (0.16 + 0.3 * tall) * (1 - 0.6 * clean), dur: 0.55, rise: 0.01, bus: "deep", at: 0.02 });
          v.cut("bubbles-2", { vol: 0.5 + 0.5 * tall, rate: about(0.9, 0.06), bus: "deep", at: 0.12 });
          return;
        }
        case "stroke":
          if (e.under) {
            v.cut(rand() < 0.5 ? "bubbles-1" : "bubbles-3", { vol: 0.35, rate: about(0.95, 0.1), bus: "deep" });
            v.tape("hiss", { vol: 0.05, dur: 0.7, rise: 0.25, hz: [300, 180], q: 0.8, bus: "deep" });
          } else {
            v.piece("near", near("stroke", 4), { vol: about(0.7, 0.15), rate: about(1, 0.07), pan: 0.25 * (rand() < 0.5 ? -1 : 1) });
            v.piece("near", near(rand() < 0.5 ? "in" : "out", 3), { vol: 0.3, rate: about(1, 0.06), at: 0.35 });
          }
          return;
        case "flow":
          // From the third on: wood, climbing, hardly there.
          if (e.count >= 3) v.strike("marimba", five(Math.min(12, e.count - 1)), Math.min(0.2, 0.09 + 0.012 * e.count), { bus: "land", short: 0.5, pan: 0.2 * (rand() - 0.5) });
          return;
      }
    },

    stand(f, n, now, out) {
      const { pose } = f.man;
      const foot = n.foot;
      const speed = Math.min(40, Math.abs(pose.speed) || 0);
      const [hz, loud] = DRAG[under];
      const slides = foot && pose.move === "slide";
      out.drag = slides ? loud * smooth01(0.3, 7, speed) : 0;
      if (slides) {
        out.dragHz = hz * (0.75 + 0.5 * smooth01(1, 9, speed));
        out.dragRate = 0.6 + 0.65 * smooth01(0, 9, speed);
      }
      const zips = foot && pose.move === "zip";
      out.wheel = zips ? 0.75 * smooth01(0.4, 9, speed) : 0;
      if (zips) out.wheelRate = 0.3 + speed / 11.5;

      if (!foot) return out;
      // Rope that carries him says so now and then.
      if ((pose.move === "swing" || pose.move === "balance" || pose.move === "climb") && now > creakAt) {
        if (creakAt > 0) v.piece("near", near("rope", 3), { vol: 0.3 + 0.3 * rand(), rate: about(0.75, 0.12) });
        creakAt = now + 0.9 + 1.6 * rand();
      }
      if (pose.move !== "swing" && pose.move !== "balance" && pose.move !== "climb") creakAt = 0;

      // Breath: heard once he has been at it for a while, and for some time after he has stopped. In twice as long as out when it is hard.
      const puff = Math.min(1, Math.max(0, pose.puff || 0));
      still = pose.move === "under" ? 0 : still + 1;
      if (puff > 0.3 && still > 6 && f.camera.under < 0.5) {
        if (now > breathAt) {
          const hard = smooth01(0.3, 1, puff);
          v.piece("near", near(breathIn ? "in" : "out", 3), { vol: (0.12 + 0.5 * hard) * about(1, 0.12), rate: about(0.95 + 0.2 * hard, 0.04) });
          breathAt = now + (breathIn ? 0.62 : 0.78) - 0.27 * hard;
          breathIn = !breathIn;
        }
      } else {
        breathAt = Math.max(breathAt, now + 0.15);
        breathIn = true;
      }
      return out;
    },
  };
}

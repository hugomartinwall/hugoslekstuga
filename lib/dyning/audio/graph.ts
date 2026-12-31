/**
 * The standing part of the sound: some sixty nodes, made once when the
 * sound starts and only ever turned up, down and round after that.
 *
 *   sea, wind, island ── world ─┬─ open ───────────────┐
 *                               └─ shut ─┐             │
 *   board ─────────┬─ past the wall ─────│─────────────┤
 *                  └─ in here with him ──┤             │
 *   the roar, going round him ───────────┴─ the pipe ──┤
 *                                                      ├─ muffle ─ step back ─┐
 *   music ─ its own shade ─────────────────────────────┤                      │
 *   what the ride does ────────────────────────────────┤                      ├─ out
 *   the bay's echo ────────────────────────────────────┘                      │
 *   under water, a rung head, the interface ──────────────────────────────────┘
 *
 *   out: no rumble below hearing ─ a gentle squeeze ─ volume ─ a ceiling
 *
 * So one filter puts everything under water at once, and going into a
 * barrel is a matter of closing one gate and opening another.
 *
 * Every kind of water is made twice. The worked-out loops are there from
 * the first press; the recordings (library.ts) come in behind them, some
 * seconds later, through the same filters and the same gates. So whatever
 * the wave does, it does to the real sea too. What is left of the
 * worked-out kind then is a body under it.
 *
 * Nothing here is set, it is eased: a level that jumps is a click, and one
 * that steps sixty times a second is a buzz.
 *
 * What belongs to the land (rooms, a town, a loudspeaker) is not here: that
 * is ground.ts, made beside this the first time there is land to hear.
 */
import type { Hearing } from "./hear";
import type { RecordName, SeaName } from "./library";
import { LOOPS } from "./recordings";
import type { Tape } from "./textures";
import { coarse, type Bus, type TapeName } from "./voices";

/** The faders. A bench may pull all but one down to hear it alone. */
export type Fader = "sea" | "ride" | "wind" | "island" | "under" | "music" | "fx" | "ui" | "radio";
export type Levels = Record<Fader, number>;

/** The mix. Turn these, not the numbers in the wiring. */
export const LEVELS: Levels = { sea: 1, ride: 1, wind: 1, island: 1, under: 1, music: 0.36, fx: 0.62, ui: 0.42, radio: 0.5 };

/** The loudest sample that can leave: a little under -3 dB of full scale, whatever happens at once. */
export const CEILING = 0.7;
/** Up to here the ceiling does nothing at all. */
const FREE = 0.5;

/** One parameter that is eased towards where it should be, and left alone while it is there. */
export class Knob {
  private last = Number.NaN;
  constructor(
    private readonly p: AudioParam,
    private readonly tau: number,
    /** Changes smaller than this share of the value are not worth a call. */
    private readonly grain = 0.01,
    private readonly least = 0.0005,
  ) {}
  to(v: number, now: number, tau = this.tau): void {
    if (!Number.isFinite(v)) return;
    if (Math.abs(v - this.last) <= Math.max(this.least, Math.abs(this.last) * this.grain)) return;
    this.last = v;
    this.p.setTargetAtTime(v, now, tau);
  }
}

export type Graph = {
  /** Where the one-shots go. What comes in at "radio" is heard once ground.ts has given it a loudspeaker. */
  readonly buses: Record<Bus, AudioNode>;
  /** Over the water: everything a head under it hears dully. And the open world, which a wave shuts out. */
  readonly above: AudioNode;
  readonly world: AudioNode;
  /** A loop or an echo is made: put it to work. */
  begin(name: TapeName, buffer: AudioBuffer): void;
  /** A recording has come: over the next seconds it takes the place of what was worked out. */
  record(name: RecordName, buffer: AudioBuffer): void;
  /** Its room is wanted for something else: what was worked out comes up again under it, and then it is gone. */
  forget(name: RecordName): void;
  /** Turn everything towards this. */
  set(h: Hearing, now: number): void;
  volume(v: number, now: number, tau: number): void;
  music(v: number, now: number, tau: number): void;
  /** Stop the loops and take the wiring apart. */
  end(): void;
};

/** How long a recording takes to come in, and to go again, s. */
const COMES_IN = 2.6;
const GOES_OUT = 1.2;

/** The ceiling's curve: straight through up to FREE, then rounding off, and never past CEILING. */
export function ceilingCurve(n = 4097): Float32Array<ArrayBuffer> {
  const c = new Float32Array(n);
  for (let i = 0; i < n; i++) {
    const x = (i / (n - 1)) * 2 - 1;
    const a = Math.abs(x);
    const y = a <= FREE ? a : FREE + (CEILING - FREE) * Math.tanh((a - FREE) / (CEILING - FREE));
    c[i] = Math.sign(x) * y;
  }
  return c;
}

/** The jet's voice: a soft whirr, most of it in the note and its octave. */
const JET = [0, 1, 0.42, 0.16, 0.12, 0.05, 0.05];

export function createGraph(ctx: BaseAudioContext, levels: Levels, rand: () => number = Math.random): Graph {
  const all: AudioNode[] = [];
  const sources: AudioScheduledSourceNode[] = [];
  const top = ctx.sampleRate * 0.45;

  const own = <T extends AudioNode>(n: T): T => {
    all.push(n);
    return n;
  };
  const gain = (v: number, ...to: AudioNode[]): GainNode => {
    const g = own(ctx.createGain());
    g.gain.value = v;
    for (const t of to) g.connect(t);
    return g;
  };
  const filter = (type: BiquadFilterType, f: number, q: number, to: AudioNode): BiquadFilterNode => {
    const n = own(ctx.createBiquadFilter());
    coarse(n);
    n.type = type;
    n.frequency.value = Math.min(top, f);
    n.Q.value = q;
    n.connect(to);
    return n;
  };
  const echo = (to: AudioNode): ConvolverNode => {
    const c = own(ctx.createConvolver());
    // The echoes come with their strength worked out (textures.ts).
    c.normalize = false;
    c.connect(to);
    return c;
  };
  /** A pan pot, or a plain wire where the browser has none. */
  const panner = (to: AudioNode): { node: AudioNode; pan: AudioParam | null } => {
    if (typeof ctx.createStereoPanner !== "function") return { node: gain(1, to), pan: null };
    const p = own(ctx.createStereoPanner());
    p.connect(to);
    return { node: p, pan: p.pan };
  };

  // ── Out ────────────────────────────────────────────────────────────
  const ceiling = own(ctx.createWaveShaper());
  ceiling.curve = ceilingCurve();
  ceiling.connect(ctx.destination);
  const volume = gain(0, ceiling);
  const squeeze = own(ctx.createDynamicsCompressor());
  // It is there for the blows, and lets go of everything under them: the sea swells and falls by itself, and has to be let.
  squeeze.threshold.value = -7;
  squeeze.knee.value = 8;
  squeeze.ratio.value = 3;
  squeeze.attack.value = 0.008;
  squeeze.release.value = 0.2;
  squeeze.connect(volume);
  const out = filter("highpass", 26, 0.7, squeeze);

  // ── Over the water, and what a head under it hears of that ─────────
  const back = gain(1, out);
  const muffle2 = filter("lowpass", 20000, 0.55, back);
  const above = filter("lowpass", 20000, 0.7, muffle2);

  // ── Two rooms: the bay, and the inside of a wave ───────────────────
  const bay = echo(above);
  const pipe = echo(above);
  const open = gain(1, above);
  const world = gain(1, open);
  const shut = gain(0, pipe);
  world.connect(shut);
  // How much the land gives back of what is done on the water in front of it.
  const answer = gain(0.2, bay);
  open.connect(answer);
  // The board is heard past the wave's wall, or in the pipe with him.
  const ride = gain(1, above);
  const rideIn = gain(0, pipe);

  // ── The one-shots and the music ────────────────────────────────────
  const wet = gain(1, above, bay);
  const land = gain(1, above);
  const radio = gain(0.6);
  const musicOut = gain(0, above, bay);
  const shade = filter("lowpass", 5200, 0.5, musicOut);

  // ── The sea ────────────────────────────────────────────────────────
  // The swell: more pressure than sound.
  const swellG = gain(0, world);
  const swell = filter("lowpass", 110, 0.8, swellG);
  // The near lip.
  const roarP = panner(world);
  const roarG = gain(0, roarP.node);
  const roarF = filter("lowpass", 600, 0.35, roarG);
  // The rest of the island's surf; in the crater, its waterfall.
  const farP = panner(world);
  const farG = gain(0, farP.node);
  const farF = filter("lowpass", 500, 0.4, farG);
  // White water: a hiss that goes first, and a crackle that stays.
  const foamG = gain(0, world);
  const foamF = filter("bandpass", 3000, 0.45, foamG);
  const fizzG = gain(0, world);
  // The lagoon.
  const lapG = gain(0, world);

  // ── The board ──────────────────────────────────────────────────────
  const board = gain(1, ride, rideIn);
  const rushG = gain(0, board);
  const rushF = filter("bandpass", 300, 0.55, rushG);
  // Chatter: the hull skipping over small stuff makes the rush itself flutter.
  const chatterG = own(ctx.createGain());
  chatterG.gain.value = 0;
  chatterG.connect(rushG.gain);
  // The thin top of it, and the fan the rail throws up on its side.
  const sprayP = panner(board);
  const sprayG = gain(0, sprayP.node);
  const sprayF = filter("bandpass", 3000, 0.6, sprayG);
  const jetG = gain(0, board);
  const jetF = filter("lowpass", 620, 0.8, jetG);

  // ── The air, and the island ────────────────────────────────────────
  const windG = gain(0, world);
  const windF = filter("bandpass", 400, 0.5, windG);
  const landP = panner(world);
  const leavesG = gain(0, landP.node);
  const insectsG = gain(0, landP.node);

  // ── Inside the wave: the roar that goes round you ──────────────────
  const wrapP = panner(pipe);
  const wrapG = gain(0, wrapP.node);
  const wrapF = filter("lowpass", 700, 0.5, wrapG);

  // ── Under water ────────────────────────────────────────────────────
  const bubblesG = gain(0, out);

  // ── What was worked out goes through these, and sinks when the real thing comes ──
  const madeNear = gain(1, roarF, wrapF);
  const madeFar = gain(1, farF);
  const madeRush = gain(1, rushF);
  const madeFoam = gain(1, foamF, sprayF);
  const madeWind = gain(1, windF);
  const madeFizz = gain(1, fizzG);

  function loop(buffer: AudioBuffer, rate: number, from: number, ...to: AudioNode[]): AudioBufferSourceNode {
    const s = own(ctx.createBufferSource());
    s.buffer = buffer;
    s.loop = true;
    s.playbackRate.value = rate;
    for (const t of to) s.connect(t);
    s.start(0, from * buffer.duration);
    sources.push(s);
    return s;
  }
  /** A recording, going round in its window. It starts anywhere in it and runs a hair faster or slower: no two visits begin alike. */
  function reel(name: keyof typeof LOOPS, buffer: AudioBuffer, rate: number, ...to: AudioNode[]): AudioBufferSourceNode {
    const { loopStart, loopEnd } = LOOPS[name];
    const s = own(ctx.createBufferSource());
    s.buffer = buffer;
    s.loop = true;
    s.loopStart = loopStart;
    s.loopEnd = loopEnd;
    // The crickets are in tune with the music, and stay it.
    s.playbackRate.value = rate * (name === "night" ? 1 : 0.985 + 0.03 * rand());
    for (const t of to) s.connect(t);
    s.start(0, loopStart + rand() * (loopEnd - loopStart));
    sources.push(s);
    return s;
  }

  /** How far each recording has come in, 0..1. */
  const come: Record<SeaName, number> = { shore: 0, roar: 0, hiss: 0, day: 0, night: 0, wind: 0, brook: 0, calls: 0 };
  type Turn = (rise: number, now: number) => void;
  /** The ones on their way in or out: what each turns up, and what it turns down. */
  const coming: { name: SeaName; at: number; way: 1 | -1; turn: Turn[] }[] = [];
  /** What was made for each when it came, and goes with it. */
  const reels = new Map<SeaName, { nodes: AudioNode[]; plays: AudioScheduledSourceNode[]; turn: Turn[] }>();
  const isSea = (name: RecordName): name is SeaName => name in come;
  function drop(name: SeaName): void {
    const r = reels.get(name);
    reels.delete(name);
    const i = coming.findIndex((c) => c.name === name);
    if (i >= 0) coming.splice(i, 1);
    come[name] = 0;
    if (!r) return;
    for (const s of r.plays) {
      s.stop();
      sources.splice(sources.indexOf(s), 1);
    }
    for (const n of r.nodes) {
      n.disconnect();
      all.splice(all.indexOf(n), 1);
    }
    if (name === "shore") bed = null;
    if (name === "roar") realRushRate = null;
    if (name === "hiss") close = null;
    if (name === "wind") realWindRate = null;
    if (name === "day") day = null;
    if (name === "night") crickets = null;
    if (name === "brook") brook = null;
  }
  /** `real` comes up under `made` until only `keep` of that is left. `match` makes the one as loud as the other, and all the way there is as much water as there was. */
  function takeOver(real: GainNode, match: number, made: GainNode, keep: number): (rise: number, now: number) => void {
    const up = new Knob(real.gain, 0.09);
    const down = new Knob(made.gain, 0.09);
    const share = 1 - keep * keep;
    return (rise, now) => {
      up.to(match * Math.sqrt(share) * rise, now);
      down.to(Math.sqrt(1 - share * rise * rise), now);
    };
  }
  /** What only a recording has: made when it comes. */
  let bed: { level: Knob; hz: Knob } | null = null;
  let close: Knob | null = null;
  let day: Knob | null = null;
  let crickets: Knob | null = null;
  let brook: { level: Knob; pan: Knob | null } | null = null;
  let realRushRate: Knob | null = null;
  let realWindRate: Knob | null = null;
  let was = 0;

  function osc(f: number, to: AudioNode): OscillatorNode {
    const o = own(ctx.createOscillator());
    o.frequency.value = f;
    o.connect(to);
    o.start();
    sources.push(o);
    return o;
  }
  const jet = osc(146.83, jetF);
  const sines = new Float32Array(JET);
  jet.setPeriodicWave(ctx.createPeriodicWave(new Float32Array(sines.length), sines));
  const flutter = osc(11, chatterG);
  flutter.type = "triangle";
  let rushRate: Knob | null = null;

  const k = {
    swell: new Knob(swellG.gain, 0.35),
    roar: new Knob(roarG.gain, 0.06),
    roarHz: new Knob(roarF.frequency, 0.12, 0.02, 1),
    roarPan: roarP.pan && new Knob(roarP.pan, 0.14, 0, 0.012),
    far: new Knob(farG.gain, 0.2),
    farHz: new Knob(farF.frequency, 0.25, 0.02, 1),
    farPan: farP.pan && new Knob(farP.pan, 0.25, 0, 0.012),
    foam: new Knob(foamG.gain, 0.12),
    foamHz: new Knob(foamF.frequency, 0.2, 0.02, 1),
    fizz: new Knob(fizzG.gain, 0.2),
    lap: new Knob(lapG.gain, 0.25),
    rush: new Knob(rushG.gain, 0.05),
    rushHz: new Knob(rushF.frequency, 0.07, 0.015, 1),
    spray: new Knob(sprayG.gain, 0.035),
    sprayHz: new Knob(sprayF.frequency, 0.06, 0.02, 1),
    sprayPan: sprayP.pan && new Knob(sprayP.pan, 0.09, 0, 0.012),
    ride: new Knob(ride.gain, 0.08),
    chatter: new Knob(chatterG.gain, 0.03),
    chatterHz: new Knob(flutter.frequency, 0.1, 0.02),
    jet: new Knob(jetG.gain, 0.12),
    jetNote: new Knob(jet.frequency, 0.13, 0, 0.04),
    jetHz: new Knob(jetF.frequency, 0.15, 0.02, 1),
    wind: new Knob(windG.gain, 0.12),
    windHz: new Knob(windF.frequency, 0.2, 0.02, 1),
    windQ: new Knob(windF.Q, 0.25, 0.03, 0.01),
    leaves: new Knob(leavesG.gain, 0.3),
    insects: new Knob(insectsG.gain, 0.5),
    landPan: landP.pan && new Knob(landP.pan, 0.2, 0, 0.012),
    open: new Knob(open.gain, 0.05),
    shut: new Knob(shut.gain, 0.06),
    rideIn: new Knob(rideIn.gain, 0.06),
    wrap: new Knob(wrapG.gain, 0.09),
    wrapHz: new Knob(wrapF.frequency, 0.2, 0.02, 1),
    wrapPan: wrapP.pan && new Knob(wrapP.pan, 0.12, 0, 0.02),
    bubbles: new Knob(bubblesG.gain, 0.08),
    muffle: new Knob(above.frequency, 0.05, 0.01, 1),
    muffle2: new Knob(muffle2.frequency, 0.05, 0.01, 1),
    back: new Knob(back.gain, 0.08),
    shade: new Knob(shade.frequency, 0.12, 0.02, 1),
    answer: new Knob(answer.gain, 0.4),
    volume: new Knob(volume.gain, 0.02, 0, 0),
    music: new Knob(musicOut.gain, 0.3, 0, 0),
  };

  return {
    buses: { music: shade, fx: above, wet, nature: world, outside: world, deep: out, ui: out, land, radio },
    above,
    world,

    begin(name, buffer) {
      switch (name) {
        // One loop at three speeds, from three places in it: nobody hears that they are the same water.
        case "churn":
          loop(buffer, 0.93, 0, madeNear);
          loop(buffer, 0.61, 0.37, madeFar, swell);
          rushRate = new Knob(loop(buffer, 0.8, 0.71, madeRush).playbackRate, 0.09, 0.015);
          return;
        case "hiss":
          loop(buffer, 1, 0, madeFoam, madeWind);
          return;
        case "fizz":
          loop(buffer, 1, 0, madeFizz);
          // The same crackle, slower and further off, is palm leaves.
          loop(buffer, 0.47, 0.4, leavesG);
          return;
        case "laps":
          // Twice, at speeds that never meet: a drop that fell every eight seconds would be a clock.
          loop(buffer, 1, 0, lapG);
          loop(buffer, 0.73, 0.55, lapG);
          return;
        case "glugs":
          loop(buffer, 0.5, 0, bubblesG);
          return;
        case "insects":
          loop(buffer, 1, 0, insectsG);
          return;
        case "air":
          bay.buffer = buffer;
          return;
        case "tube":
          pipe.buffer = buffer;
          return;
      }
    },

    record(name, buffer) {
      if (!isSea(name)) return;
      // It has been here before, and is not quite gone.
      drop(name);
      const nodes = all.length;
      const plays = sources.length;
      const turn: Turn[] = [];
      switch (name) {
        case "shore": {
          const g = gain(0, world);
          const f = filter("lowpass", 2000, 0.4, g);
          reel(name, buffer, 1, f);
          bed = { level: new Knob(g.gain, 0.3), hz: new Knob(f.frequency, 0.3, 0.02, 1) };
          break;
        }
        // One recording at three speeds, from three places in it, as with the loop it takes over from.
        case "roar": {
          const near = gain(0, roarF, wrapF);
          const far = gain(0, farF);
          const hull = gain(0, rushF);
          reel(name, buffer, 1, near);
          reel(name, buffer, 0.78, far);
          realRushRate = new Knob(reel(name, buffer, 0.8, hull).playbackRate, 0.09, 0.015);
          turn.push(takeOver(near, 2, madeNear, 0.4), takeOver(far, 2.1, madeFar, 0.3), takeOver(hull, 2.7, madeRush, 0.55));
          break;
        }
        case "hiss": {
          const foam = gain(0, foamF, sprayF);
          const old = gain(0, fizzG);
          const ears = gain(0, above);
          reel(name, buffer, 1, foam, ears);
          reel(name, buffer, 0.82, old);
          close = new Knob(ears.gain, 0.12);
          turn.push(takeOver(foam, 6, madeFoam, 0), takeOver(old, 4, madeFizz, 0.4));
          break;
        }
        case "wind": {
          const g = gain(0, windF);
          realWindRate = new Knob(reel(name, buffer, 1, g).playbackRate, 0.25, 0.02);
          turn.push(takeOver(g, 2.3, madeWind, 0));
          break;
        }
        case "day": {
          const g = gain(0, landP.node);
          reel(name, buffer, 1, g);
          day = new Knob(g.gain, 0.5);
          break;
        }
        case "night": {
          const g = gain(0, landP.node);
          reel(name, buffer, 1, g);
          crickets = new Knob(g.gain, 0.5);
          break;
        }
        case "brook": {
          const p = panner(world);
          const g = gain(0, p.node);
          reel(name, buffer, 1, g);
          brook = { level: new Knob(g.gain, 0.2), pan: p.pan && new Knob(p.pan, 0.25, 0, 0.012) };
          break;
        }
        case "calls":
          break;
      }
      reels.set(name, { nodes: all.slice(nodes), plays: sources.slice(plays), turn });
      coming.push({ name, at: 0, way: 1, turn });
    },

    forget(name) {
      if (!isSea(name)) return;
      const r = reels.get(name);
      const c = coming.find((q) => q.name === name);
      if (c) c.way = -1;
      else if (r) coming.push({ name, at: 1, way: -1, turn: r.turn });
    },

    set(h, now) {
      const u = h.under;
      const b = h.tube;
      const { sea, ride: deck, wind, island, under } = levels;
      const since = Math.min(0.2, Math.max(0, now - was));
      was = now;
      for (let i = coming.length - 1; i >= 0; i--) {
        const c = coming[i];
        c.at = Math.min(1, c.at + (c.way * since) / (c.way > 0 ? COMES_IN : GOES_OUT));
        if (c.at <= 0) {
          for (const t of c.turn) t(0, now);
          drop(c.name);
          continue;
        }
        come[c.name] = Math.sin((c.at * Math.PI) / 2);
        for (const t of c.turn) t(come[c.name], now);
        if (c.at === 1) coming.splice(i, 1);
      }
      bed?.level.to(sea * h.bed * come.shore, now);
      bed?.hz.to(h.bedHz, now);
      // The real roar has a floor of its own.
      k.swell.to(sea * (1 - 0.25 * come.roar) * (0.95 * h.swell + 0.55 * h.roar * h.roarDepth), now);
      k.roar.to(sea * 1.3 * h.roar * (1 - 0.35 * b), now);
      k.roarHz.to(h.roarHz, now);
      k.roarPan?.to(h.roarPan, now);
      // The waterfall is falling water like the rest: it borrows the far surf's place in here, by how loud each of them is.
      const surf = 1.15 * h.far * sea;
      const fall = 1.9 * h.falls * island * (1 - 0.45 * come.brook);
      const both = surf * surf + fall * fall + 1e-9;
      const share = (fall * fall) / both;
      k.far.to(Math.sqrt(both), now);
      k.farHz.to(h.farHz + (900 + 4200 * h.falls - h.farHz) * share, now);
      k.farPan?.to(h.farPan + (h.fallsPan - h.farPan) * share, now);
      // Thick foam is a hiss, thin foam is single bubbles; a wave on sand is a little of both.
      k.foam.to(sea * Math.hypot(0.34 * h.foam * h.foam, 0.1 * h.wash), now);
      k.foamHz.to(2300 + 1900 * Math.max(h.foam, 0.4 * h.wash), now);
      k.fizz.to(sea * Math.hypot(0.36 * h.fizz, 0.22 * h.wash), now);
      k.lap.to(sea * (0.46 - 0.12 * come.calls) * h.lap, now);

      // When a section comes down beside him, that is what he hears; the board is there again as it passes.
      const heard = deck * h.rush * (1 - 0.45 * Math.min(1, h.roar));
      k.rush.to(0.85 * heard, now);
      k.rushHz.to(h.rushHz, now);
      rushRate?.to(h.rushRate, now);
      realRushRate?.to(h.rushRate, now);
      const thin = 0.1 * h.rush * h.rush;
      const fan = 0.62 * h.rail;
      k.spray.to(deck * Math.hypot(thin, fan), now);
      k.sprayHz.to(h.railHz, now);
      k.sprayPan?.to((h.railPan * fan) / (fan + thin + 1e-4), now);
      k.chatter.to(0.75 * h.chatter * heard, now);
      k.chatterHz.to(h.chatterHz, now);
      k.jet.to(deck * 0.075 * Math.pow(h.jet, 0.9), now);
      k.jetNote.to(h.jetHz, now);
      k.jetHz.to(380 + 700 * h.jet, now);

      // Wind in the ears is a rush; faster, it finds an edge to whistle on.
      const q = 0.5 + 3 * h.whistle;
      k.wind.to(wind * 0.62 * h.wind * Math.sqrt(q / 0.5), now);
      k.windHz.to(h.windHz, now);
      k.windQ.to(q, now);
      // There is little high up in the real one. So it is played faster as it blows harder, and stays under the filter.
      realWindRate?.to(Math.min(2.4, Math.max(0.8, h.windHz / 390)), now);

      k.leaves.to(island * 0.2 * h.leaves, now);
      k.insects.to(island * 0.2 * h.insects * Math.sqrt(1 - come.night * come.night), now);
      crickets?.to(island * 0.7 * h.insects * come.night, now);
      day?.to(island * 1.1 * h.birds * come.day, now);
      brook?.level.to(island * 6 * h.falls * come.brook, now);
      brook?.pan?.to(h.fallsPan, now);
      k.landPan?.to(h.landPan, now);
      k.answer.to(h.echo, now);

      // The barrel: the door of the world shuts, and what comes through comes through the wall.
      k.open.to(1 - 0.93 * b, now);
      // He gets used to it in there, or a long one would wear him out. The way out has the more to open to.
      const calm = 1 - 0.3 * h.stay;
      k.shut.to(1.05 * b * calm, now);
      k.ride.to(1 - 0.82 * b, now);
      k.rideIn.to(0.6 * b, now);
      k.wrap.to(sea * 1.3 * b * calm * (0.45 + 0.55 * h.roarDepth) * (0.25 + 1.1 * h.surge), now);
      k.wrapHz.to((500 + 500 * (1 - h.roarDepth)) * (0.65 + 0.9 * h.surge), now);
      if (b > 0.01) k.wrapPan?.to(0.6 * Math.sin(now * 1.45), now);
      // The wall runs past both ears, an arm's length off: the one thing in there that is not muffled.
      close?.to(sea * 0.4 * b * calm * (0.15 + 0.85 * h.surge) * come.hiss, now);

      // Under water everything overhead goes dull at once, and there is another world.
      const dull = 20000 * Math.pow(0.018, u);
      k.muffle.to(Math.min(top, dull), now);
      k.muffle2.to(Math.min(top, dull * 1.3), now);
      k.back.to((1 - 0.35 * u) * (1 - 0.5 * h.hush), now);
      k.bubbles.to(under * (0.42 - 0.14 * come.calls) * u, now);

      k.shade.to(Math.max(420, (5200 - 2200 * h.night) * (1 - 0.8 * b)), now);
    },

    volume(v, now, tau) {
      k.volume.to(v, now, tau);
    },
    music(v, now, tau) {
      k.music.to(v * levels.music, now, tau);
    },

    end() {
      for (const s of sources) {
        try {
          s.stop();
        } catch {
          // Already stopped.
        }
      }
      for (const n of all) n.disconnect();
      sources.length = 0;
      all.length = 0;
      reels.clear();
      coming.length = 0;
    },
  };
}

/** Samples into a buffer the context can play. */
export function toBuffer(ctx: BaseAudioContext, tape: Tape): AudioBuffer {
  const b = ctx.createBuffer(tape.ch.length, tape.ch[0].length, tape.rate);
  tape.ch.forEach((d, i) => b.getChannelData(i).set(d));
  return b;
}

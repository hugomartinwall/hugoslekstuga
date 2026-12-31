/**
 * The standing part of the sound ashore: some thirty nodes beside those of
 * graph.ts, made the first time he comes near land and only ever turned
 * after that.
 *
 *   what he does ─────────┬──────────────────────────── above
 *                         ├─ the lane's echo ─────────┤
 *                         └─ the hall's echo ─────────┘
 *   the radio: a small cone ─ what is in the way ─ how far, which side ─ (as what he does)
 *   the town, the harbour ─ how far, which side ─ the world outside
 *   a slide, a wheel on a wire ─ (as what he does)
 *
 * The rooms are echoes that everything he does goes through in part. How
 * much of each is the ear's to say (ashore.ts).
 */
import type { Nearby } from "./ashore";
import { BEDS, STRIPS, type BedName } from "./cuts";
import { Knob } from "./graph";
import type { RecordName } from "./library";
import { coarse, type TapeName } from "./voices";

/** What he does that lasts: made in feet.ts. */
export type Doing = {
  /** Sliding: how loud, how bright (Hz), how fast the grit goes by. */
  drag: number;
  dragHz: number;
  dragRate: number;
  /** Hanging from a wheel on a wire. */
  wheel: number;
  wheelRate: number;
};
export const makeDoing = (): Doing => ({ drag: 0, dragHz: 1500, dragRate: 1, wheel: 0, wheelRate: 1 });

/** A loudspeaker, as it is heard from here: made in radio.ts. */
export type Speaker = {
  vol: number;
  pan: number;
  /** What it leaves of the bottom and the top, Hz, and what the air and the walls leave after that. */
  low: number;
  high: number;
  air: number;
};

export type Ground = {
  begin(name: TapeName, buffer: AudioBuffer): void;
  record(name: RecordName, buffer: AudioBuffer, late: number): void;
  /** It has to go: the memory is wanted. */
  forget(name: RecordName, now: number): void;
  set(n: Nearby, d: Doing, s: Speaker, now: number): void;
  end(): void;
};

/** The cone of a small radio: it cannot go far, and gives up softly. */
function cone(n = 1025): Float32Array<ArrayBuffer> {
  const c = new Float32Array(n);
  for (let i = 0; i < n; i++) {
    const x = (i / (n - 1)) * 2 - 1;
    // A little more give one way than the other: that is what makes it paper and not tape.
    c[i] = Math.tanh(1.7 * x + 0.12 * x * x) / 1.7;
  }
  return c;
}

export function createGround(
  ctx: BaseAudioContext,
  /** Where it goes: over the water, and the open world outside. What he does and what the radio plays come in by their own doors. */
  to: { above: AudioNode; world: AudioNode; land: AudioNode; radio: AudioNode },
  levels: { fx: number; island: number },
  rand: () => number,
  low = false,
): Ground {
  const all: AudioNode[] = [];
  const top = ctx.sampleRate * 0.45;
  const own = <T extends AudioNode>(n: T): T => {
    all.push(n);
    return n;
  };
  const gain = (v: number, ...into: AudioNode[]): GainNode => {
    const g = own(ctx.createGain());
    g.gain.value = v;
    for (const t of into) g.connect(t);
    return g;
  };
  const filter = (type: BiquadFilterType, f: number, q: number, into: AudioNode): BiquadFilterNode => {
    const n = own(ctx.createBiquadFilter());
    coarse(n);
    n.type = type;
    n.frequency.value = Math.min(top, f);
    n.Q.value = q;
    n.connect(into);
    return n;
  };
  const panner = (into: AudioNode): { node: AudioNode; pan: AudioParam | null } => {
    if (typeof ctx.createStereoPanner !== "function") return { node: gain(1, into), pan: null };
    const p = own(ctx.createStereoPanner());
    p.connect(into);
    return { node: p, pan: p.pan };
  };
  const echo = (): ConvolverNode => {
    const c = own(ctx.createConvolver());
    c.normalize = false;
    c.connect(to.above);
    return c;
  };

  // ── The rooms ──────────────────────────────────────────────────────
  const lane = echo();
  const laneG = gain(0, lane);
  // A phone with enough to do has one room: the hall is the same lane, only more of it.
  const hall = low ? null : echo();
  const hallG = gain(0, hall ?? lane);
  to.land.connect(laneG);
  to.land.connect(hallG);

  // ── The radio ──────────────────────────────────────────────────────
  const setP = panner(to.land);
  const setG = gain(0, setP.node);
  const setAir = filter("lowpass", 9000, 0.4, setG);
  const paper = own(ctx.createWaveShaper());
  paper.curve = cone();
  paper.connect(setAir);
  const setHigh = filter("lowpass", 4600, 0.8, paper);
  const setLow = filter("highpass", 260, 0.8, setHigh);
  to.radio.connect(setLow);

  // ── What lasts ─────────────────────────────────────────────────────
  const dragG = gain(0, to.land);
  const dragF = filter("bandpass", 1500, 0.5, dragG);
  const wheelG = gain(0, to.land);
  const wheelF = filter("lowpass", 6000, 0.5, wheelG);

  const k = {
    lane: new Knob(laneG.gain, 0.12),
    hall: new Knob(hallG.gain, 0.12),
    set: new Knob(setG.gain, 0.14, 0.01, 0.0002),
    setPan: setP.pan && new Knob(setP.pan, 0.12, 0, 0.012),
    setLow: new Knob(setLow.frequency, 0.12, 0.02, 1),
    setHigh: new Knob(setHigh.frequency, 0.12, 0.02, 1),
    setAir: new Knob(setAir.frequency, 0.2, 0.02, 1),
    drag: new Knob(dragG.gain, 0.03),
    dragHz: new Knob(dragF.frequency, 0.06, 0.02, 1),
    wheel: new Knob(wheelG.gain, 0.05),
  };
  let dragRate: Knob | null = null;
  let wheelRate: Knob | null = null;

  /** Everything that came with a recording and goes with it. */
  type Reel = { sources: AudioBufferSourceNode[]; nodes: AudioNode[]; levels: AudioParam[] };
  const reels = new Map<RecordName, Reel>();
  type Bed = { level: Knob; hz: Knob; pan: Knob | null; pan2: Knob | null };
  const beds: Partial<Record<BedName, Bed>> = {};
  const dying: AudioScheduledSourceNode[] = [];

  function round(buffer: AudioBuffer, from: number, until: number, rate: number, ...into: AudioNode[]): AudioBufferSourceNode {
    const s = ctx.createBufferSource();
    s.buffer = buffer;
    s.loop = true;
    s.loopStart = from;
    s.loopEnd = until;
    s.playbackRate.value = rate;
    for (const t of into) s.connect(t);
    s.start(0, from + rand() * (until - from));
    return s;
  }

  return {
    begin(name, buffer) {
      if (name === "lane") lane.buffer = buffer;
      if (name === "hall" && hall) hall.buffer = buffer;
    },

    record(name, buffer, late) {
      if (name === "town" || name === "harbour") {
        const { loopStart, loopEnd } = BEDS[name];
        const mark = all.length;
        const f = filter("lowpass", 2000, 0.4, to.world);
        const g = gain(0, f);
        const one = panner(g);
        const sources = [round(buffer, loopStart, loopEnd, 1, one.node)];
        let two: AudioParam | null = null;
        if (name === "town" && !low) {
          // The same people from another moment, on the other side: a street and not a spot.
          const p = panner(g);
          two = p.pan;
          sources.push(round(buffer, loopStart, loopEnd, 0.93, p.node));
        }
        reels.set(name, { sources, nodes: all.splice(mark), levels: [g.gain] });
        beds[name] = { level: new Knob(g.gain, 0.4), hz: new Knob(f.frequency, 0.4, 0.02, 1), pan: one.pan && new Knob(one.pan, 0.3, 0, 0.012), pan2: two && new Knob(two, 0.3, 0, 0.012) };
      } else if (name === "near") {
        const { drag, wheel } = STRIPS.near.cuts;
        const grit = round(buffer, drag[0] + late, drag[0] + drag[1] + late, 1, dragF);
        const ball = round(buffer, wheel[0] + late, wheel[0] + wheel[1] + late, 1, wheelF);
        dragRate = new Knob(grit.playbackRate, 0.08, 0.02);
        wheelRate = new Knob(ball.playbackRate, 0.08, 0.01);
        reels.set(name, { sources: [grit, ball], nodes: [], levels: [] });
      }
    },

    forget(name, now) {
      const r = reels.get(name);
      if (!r) return;
      reels.delete(name);
      for (const p of r.levels) p.setTargetAtTime(0, now, 0.15);
      for (const s of r.sources) {
        dying.push(s);
        s.onended = () => {
          s.onended = null;
          s.disconnect();
          const i = dying.indexOf(s);
          if (i >= 0) dying.splice(i, 1);
          if (s === r.sources[0]) for (const n of r.nodes) n.disconnect();
        };
        s.stop(now + 1);
      }
      if (name === "town" || name === "harbour") delete beds[name];
      if (name === "near") dragRate = wheelRate = null;
    },

    set(n, d, s, now) {
      k.lane.to(0.9 * n.lane, now);
      k.hall.to((low ? 1.3 : 0.85) * n.hall, now);
      const town = beds.town;
      if (town) {
        // From in a shop they are the people out there. On a phone one player does the work of two.
        town.level.to(levels.island * (low ? 0.88 : 0.62) * n.town * (1 - 0.45 * n.hall), now);
        town.hz.to((800 + 3600 * n.town) * (1 - Math.max(0.35 * n.lee, 0.45 * n.hall)), now);
        // Wide when he is in the middle of it, a direction when it is over there.
        const wide = 0.75 * n.town;
        town.pan?.to(Math.max(-1, Math.min(1, n.townPan * (1 - wide) - wide)), now);
        town.pan2?.to(Math.max(-1, Math.min(1, n.townPan * (1 - wide) + wide)), now);
      }
      const harbour = beds.harbour;
      if (harbour) {
        harbour.level.to(levels.island * 0.85 * n.harbour, now);
        harbour.hz.to(900 + 6000 * n.harbour, now);
        harbour.pan?.to(n.harbourPan * (1 - 0.6 * n.harbour), now);
      }
      k.set.to(s.vol, now);
      if (s.vol > 0.001) {
        k.setPan?.to(s.pan, now);
        k.setLow.to(s.low, now);
        k.setHigh.to(Math.min(top, s.high), now);
        k.setAir.to(Math.min(top, s.air), now);
      }
      // The filter keeps less than half of what goes in.
      k.drag.to(1.8 * levels.fx * d.drag, now);
      if (d.drag > 0.001) {
        k.dragHz.to(d.dragHz, now);
        dragRate?.to(d.dragRate, now);
      }
      k.wheel.to(levels.fx * d.wheel, now);
      if (d.wheel > 0.001) wheelRate?.to(d.wheelRate, now);
    },

    end() {
      const stop = (s: AudioScheduledSourceNode) => {
        try {
          s.stop();
        } catch {
          // Already stopped.
        }
        s.onended = null;
        s.disconnect();
      };
      for (const r of reels.values()) {
        r.sources.forEach(stop);
        for (const n of r.nodes) n.disconnect();
      }
      dying.forEach(stop);
      for (const n of all) n.disconnect();
      reels.clear();
      all.length = 0;
      dying.length = 0;
    },
  };
}

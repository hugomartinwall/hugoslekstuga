/**
 * One of them for one picture: what he does, turned into bones.
 *
 * Under everything lies a clip from the library (standing about, walking,
 * sitting, dancing). Over it comes what his place asks for: feet on this
 * floor from that seat, hands on that table. And over that what he makes of
 * the moment: his head goes round, an arm goes up. Whatever changes goes
 * over from what was shown last, so nobody ever jumps from one to another.
 */
import type { Busy, Doing, Mood, Person } from "../../sim/people";
import { K, maskOf, Mix, type Clip, type Moves } from "../gait/clips";
import { Bones, clamp, DEG, ease, HANGS, mix, type Frame } from "./bones";
import { ARMS, handsFor, resetArms, type Idle, type Work } from "./hands";

const JOINTS = 19;
const LONG = JOINTS * 4 + 3;
const TURN = Math.PI * 2;

/** What is remembered of each of them from one picture to the next. */
export type State = {
  id: string;
  key: string;
  /** Turns against the bone above, and the hips: as shown before he changed his mind, and as shown last. */
  was: Float64Array;
  now: Float64Array;
  k: number;
  long: number;
  phase: number;
  walked: number;
  pace: number;
  /** His head: round and up, and how much of it is meant. */
  a: number;
  e: number;
  on: number;
  busy: Busy | Idle | "";
  busyOn: number;
  /** The hands, left and right: where they are held, and how much of that counts. */
  hands: Float64Array;
  low: number;
  bow: number;
  /** How far he leans back in his chair. */
  lean: number;
  mood: number;
  /** The light of the lamps where he is, against that where the camera's man is. */
  lit: [number, number, number];
  /** What he has in his hands (props.ts), and how it lies in his own axes: a matrix, column by column. */
  thing: string | null;
  held: number[];
  fresh: boolean;
};
export const makeState = (): State => ({ id: "", key: "", was: new Float64Array(LONG), now: new Float64Array(LONG), k: 1, long: 0.4, phase: 0, walked: 0, pace: 0, a: 0, e: 0, on: 0, busy: "", busyOn: 0, hands: new Float64Array(8), low: 0, bow: 0, lean: 0, mood: 0, lit: [0, 0, 0], thing: null, held: new Array<number>(16).fill(0), fresh: true });

const GAITS = ["stroll", "walk", "brisk", "jog"] as const;
/** To look past somebody one does now and then, not all the time. */
const IDLES = ["idle", "idle_b", "idle", "idle_b", "idle_look"] as const;
const DANCES = ["dance", "dance_b", "dance_c"] as const;
const SAYS = ["talk", "talk_b"] as const;
const BOTH = maskOf({ L: 1, R: 1 });
const UPPER = maskOf({ L: 1, R: 1, chest: 0.5, head: 0.4 });
const RIGHT = maskOf({ R: 1, chest: 0.5 });
const SHOWN: Readonly<Partial<Record<Mood, string>>> = { wave: "wave", cheer: "cheer", point: "point", shaka: "shaka" };

/** A number of his own for the n-th time he makes up his mind. */
const pick = (own: number, n: number, c = 0): number => {
  const v = Math.sin(own * 12.9898 + n * 78.233 + c * 37.719) * 43758.5453;
  return v - Math.floor(v);
};

export type Puppet = {
  readonly bones: Bones;
  /** Poses him. `dt`: since he was posed last. In `bones` is then where everything of his is, in his own axes, m. */
  pose(f: Frame, p: Person, s: State, dt: number, calm: boolean): void;
  /** What his hands were doing: for what he holds in them. */
  readonly work: Work;
};

export function createPuppet(moves: Moves): Puppet {
  const b = new Bones();
  const m = new Mix();
  const o = new Mix();
  const clip = (n: string): Clip => moves.get(n);
  const gaits = GAITS.map(clip);
  const idles = IDLES.map(clip);
  const dances = DANCES.map(clip);
  const says = SAYS.map(clip);
  const listens = clip("talk_c");
  const sits = clip("sit");
  const edges = clip("sit_edge");
  const leans = clip("lean");
  const lies = clip("hammock");
  const phones = clip("phone");
  const shown = Object.fromEntries(Object.entries(SHOWN).map(([k, v]) => [k, clip(v)])) as Partial<Record<Mood, Clip>>;
  const work: Work = { t: 0, own: 0, size: 1, desk: 0, at: 0, hips: 0, shoulder: 0, chest: 0, head: 0, headZ: 0, eyes: 0, seated: false, low: false, bow: 0, twist: 0, dip: 0, look: null, arms: ARMS, tip: 0, hit: 0, belly: [0, 0, 0], nape: [0, 0, 0], front: [0, 0, 1] };

  /** Turns joint j of the mix about an axis of the bone it hangs from. */
  function nudge(j: number, x: number, y: number, z: number, a: number): void {
    const s = Math.sin(a / 2);
    const aw = Math.cos(a / 2);
    const ax = x * s;
    const ay = y * s;
    const az = z * s;
    const { q } = m;
    const i = j * 4;
    const bx = q[i];
    const by = q[i + 1];
    const bz = q[i + 2];
    const bw = q[i + 3];
    q[i] = aw * bx + ax * bw + ay * bz - az * by;
    q[i + 1] = aw * by - ax * bz + ay * bw + az * bx;
    q[i + 2] = aw * bz + ax * by - ay * bx + az * bw;
    q[i + 3] = aw * bw - ax * bx - ay * by - az * bz;
  }
  /** Takes a part of joint j's own turn away. */
  function still(j: number, k: number): void {
    const { q } = m;
    const i = j * 4;
    const w = q[i + 3] < 0 ? -1 : 1;
    let l = 0;
    for (let c = 0; c < 4; c++) {
      q[i + c] = q[i + c] * w * (1 - k) + (c === 3 ? k : 0);
      l += q[i + c] * q[i + c];
    }
    l = Math.sqrt(l) || 1;
    for (let c = 0; c < 4; c++) q[i + c] /= l;
  }

  /** Something from a list, another one every so often, the new one coming up as the old one goes. */
  function turns(list: readonly Clip[], t: number, own: number, every: number, share: number, over = 1.2): void {
    const n = Math.floor(t / every);
    const k = ease(0, over, t - n * every);
    const a = list[Math.floor(pick(own, n - 1) * list.length)];
    const c = list[Math.floor(pick(own, n) * list.length)];
    if (a !== c && k < 1) m.add(a, t / a.seconds + own, share * (1 - k));
    m.add(c, t / c.seconds + own, a === c ? share : share * k);
  }

  function base(p: Person, s: State, f: Frame, t: number, size: number, dt: number): void {
    const does: Doing = p.does;
    const { own } = p;
    m.clear();
    switch (does) {
      case "walk": {
        // As far as he has gone, so far have his feet: they do not slide.
        const v = s.pace / size;
        let i = 0;
        while (i < gaits.length - 2 && v > gaits[i + 1].speed) i++;
        const e = clamp((v - gaits[i].speed) / (gaits[i + 1].speed - gaits[i].speed), 0, 1);
        const long = mix(gaits[i].metres, gaits[i + 1].metres, e) * size * clamp(v / gaits[0].speed, 0.45, 1);
        s.phase += clamp(p.stride - s.walked, 0, 1.5) / Math.max(0.3, long);
        const share = ease(0.02, 0.5, v);
        if (share < 1) turns(idles, t, own, 8.3, 1 - share);
        m.add(gaits[i], s.phase + own, (1 - e) * share);
        m.add(gaits[i + 1], s.phase + own, e * share);
        break;
      }
      case "sit":
      case "straddle":
        m.add(sits, t / sits.seconds + own, 1);
        break;
      case "edge":
        m.add(edges, t / (edges.seconds * (0.9 + 0.3 * pick(own, 3))) + own, 1);
        break;
      case "lie":
        m.add(lies, t / lies.seconds + own, 1);
        break;
      case "lean":
        m.add(leans, t / leans.seconds + own, 1, pick(own, 4) < 0.5);
        break;
      case "dance": {
        // One beat for all, and nobody quite on it.
        const n = Math.floor(t / 13);
        const k = ease(0, 0.9, t - n * 13);
        for (const [w, share] of [[n - 1, 1 - k], [n, k]] as const) {
          if (share < 1e-3) continue;
          const c = dances[Math.floor(pick(own, w, 7) * dances.length)];
          m.add(c, (t / 1.1) * (1.1 / c.seconds) + 0.12 * pick(own, w, 8), share, pick(own, w, 9) < 0.5);
        }
        break;
      }
      default:
        if (p.busy === "talk") turns(says, t, own, 7.1, 1, 0.6);
        else if (p.busy === "listen") m.add(listens, t / listens.seconds + own, 1);
        else if (p.busy === "phone") m.add(phones, t / phones.seconds + own, 1);
        else turns(idles, t, own, 8.3, 1);
    }
    m.end();
    s.walked = p.stride;
    void dt;
    void f;
  }

  function pose(f: Frame, p: Person, s: State, dt: number, calm: boolean): void {
    b.f = f;
    const size = f.leg / moves.leg;
    const { own } = p;
    // His own clock: a little quicker or slower than everybody else's.
    const t = (own + p.since) * (0.93 + 0.14 * pick(own, 1)) + own;
    s.pace += (p.speed / p.tall - s.pace) * (s.fresh ? 1 : Math.min(1, 10 * dt));
    if (s.fresh) s.walked = p.stride;
    const afloat = p.does === "straddle";
    const seated = p.does === "sit" || p.does === "edge" || afloat;
    const seat = p.seat / p.tall;

    // ---- the clip under it all
    base(p, s, f, t, size, dt);
    if (p.does !== "walk") still(K.head, 0.45);
    if (seated && (p.busy === "talk" || p.busy === "listen" || p.speaks > 0.3)) {
      o.clear();
      const c = says[Math.floor(pick(own, Math.floor(t / 7.1)) * 2)];
      o.add(c, t / c.seconds + own, 1);
      o.end();
      m.over(o, p.busy === "listen" ? 0 : clamp(p.speaks, 0, 1) * 0.85, UPPER, 0);
    }
    if (!seated && p.does !== "lie" && p.does !== "walk" && p.does !== "dance" && p.speaks > 0.05 && p.busy !== "talk" && p.desk > 0) {
      o.clear();
      o.add(says[1], t / says[1].seconds + own, 1);
      o.end();
      m.over(o, p.speaks * 0.7, UPPER, 0);
    }

    // ---- over from what was shown before
    const key = `${p.does}${p.does === "stand" ? (p.busy === "talk" ? "t" : p.busy === "listen" ? "l" : p.busy === "phone" ? "p" : "") : ""}`;
    if (key !== s.key) {
      s.was.set(s.now);
      s.k = s.fresh ? 1 : 0;
      s.long = s.key.startsWith("sit") || key.startsWith("sit") ? 1.0 : p.does === "walk" ? 0.35 : 0.5;
      s.key = key;
    }
    s.k = Math.min(1, s.k + dt / s.long);
    // Hips in his own metres now: over the floor his feet are on, or over what he sits and lies on.
    const h = m.h;
    for (let c = 0; c < 3; c++) h[c] *= size;
    if (p.does === "sit") h[1] = seat + (h[1] - 0.45 * size) * (seat < 0.2 ? 1.05 : 1);
    // On a board: the deck is right under him.
    if (afloat) h[1] = 0.105 * size;
    if (s.k < 1) {
      const k = ease(0, 1, s.k);
      const { was } = s;
      for (let j = 0; j < JOINTS; j++) {
        const i = j * 4;
        const d = was[i] * m.q[i] + was[i + 1] * m.q[i + 1] + was[i + 2] * m.q[i + 2] + was[i + 3] * m.q[i + 3];
        const w = d < 0 ? -(1 - k) : 1 - k;
        let l = 0;
        for (let c = 0; c < 4; c++) {
          m.q[i + c] = was[i + c] * w + m.q[i + c] * k;
          l += m.q[i + c] * m.q[i + c];
        }
        l = Math.sqrt(l) || 1;
        for (let c = 0; c < 4; c++) m.q[i + c] /= l;
      }
      for (let c = 0; c < 3; c++) h[c] = was[JOINTS * 4 + c] * (1 - k) + h[c] * k;
      // One gets up over one's feet, and sits down the same way.
      if (s.long >= 1) nudge(K.chest, 1, 0, 0, 0.55 * Math.sin(Math.PI * k));
    }
    s.now.set(m.q);
    s.now.set(h, JOINTS * 4);

    // ---- a moment's gesture
    const { mood } = p;
    const show = mood ? ease(0, 0.14, p.k) * (1 - ease(0.84, 1, p.k)) : 0;
    s.mood += (show - s.mood) * Math.min(1, 14 * dt);
    let armL = 1;
    let armR = 1;
    const c = mood ? shown[mood] : undefined;
    if (c && show > 0 && p.does !== "lie") {
      const mirror = c.arms === "R" && (p.busy === "guitar" || pick(own, 12) < 0.18);
      o.clear();
      o.add(c, p.k, 1, mirror);
      o.end();
      m.over(o, show, c.arms === "LR" ? BOTH : mirror ? LEFT : RIGHT, 0);
      if (c.arms === "LR" || !mirror) armR = 1 - show;
      if (c.arms === "LR" || mirror) armL = 1 - show;
    }
    if (mood === "nod") nudge(K.head, 1, 0, 0, 0.3 * Math.sin(p.k * TURN * 1.5) * show);
    if (mood === "laugh") {
      nudge(K.chest, 1, 0, 0, (-0.16 + 0.05 * Math.sin(p.k * 46)) * show);
      nudge(K.head, 1, 0, 0, -0.22 * show);
    }
    if (mood === "wince") {
      nudge(K.chest, 1, 0, 0, 0.16 * show);
      nudge(K.head, 0, 1, 0, (pick(own, 13) < 0.5 ? -0.4 : 0.4) * show);
      nudge(K.head, 1, 0, 0, 0.18 * show);
    }
    if (mood === "startled") nudge(K.chest, 1, 0, 0, -0.14 * show);

    // ---- what his hands are at
    const busy: Busy | Idle | "" = p.does === "walk" || p.does === "dance" ? (p.busy === "tray" ? "tray" : "") : ownWay(p, t);
    if (busy !== s.busy) {
      s.busyOn = s.fresh ? 1 : Math.max(0, s.busyOn - 3.2 * dt);
      if (s.busyOn <= 0 || s.fresh) s.busy = busy;
    } else s.busyOn = Math.min(1, s.busyOn + (s.fresh ? 1 : 2.4 * dt));
    if (s.fresh) s.busy = busy;
    const w = work;
    w.t = t;
    w.own = own;
    w.size = f.tall / 1.8;
    w.desk = p.desk / p.tall;
    w.at = p.deskAt / p.tall;
    w.seated = seated;
    w.low = seat < 0.25 && p.does === "sit";
    w.bow = w.twist = w.dip = 0;
    w.look = null;
    w.hit = p.hit;
    w.hips = h[1];
    resetArms();
    // Once to hear how he bends for it, and again below, when his shoulders are where they will be.
    w.shoulder = h[1] + 0.52 * w.size;
    w.head = h[1] + 0.68 * w.size;
    w.headZ = 0.05;
    w.eyes = w.head + 0.07;
    w.chest = h[1] + 0.3 * w.size;
    if (s.busy) handsFor(s.busy, w);
    const kneel = p.does === "kneel";
    const rail = p.does === "rail";
    let bow = w.bow * s.busyOn;
    if (rail) bow += 0.42;
    if (kneel) bow += 0.18;
    s.bow += (bow - s.bow) * (s.fresh ? 1 : Math.min(1, 8 * dt));
    if (Math.abs(s.bow) > 1e-3 && p.does !== "lie") {
      nudge(K.hips, 1, 0, 0, s.bow * (seated ? 0.35 : 0.55));
      nudge(K.chest, 1, 0, 0, s.bow * (seated ? 0.65 : 0.45));
      nudge(K.head, 1, 0, 0, -s.bow * 0.45);
    }
    s.lean += ((p.does === "sit" ? p.back : 0) - s.lean) * (s.fresh ? 1 : Math.min(1, 3 * dt));
    if (s.lean > 0.02) {
      // Into the cloth: the back goes down, the head stays up to see something.
      nudge(K.hips, 1, 0, 0, -0.92 * s.lean);
      nudge(K.chest, 1, 0, 0, -0.12 * s.lean);
      nudge(K.head, 1, 0, 0, 0.62 * s.lean);
    }
    if (w.twist) nudge(K.chest, 0, 1, 0, w.twist * s.busyOn);
    // He breathes.
    nudge(K.chest, 1, 0, 0, -0.016 * Math.sin((t * TURN) / 3.9));

    // ---- his trunk and his head
    const kept = f.kept;
    const { q, p: P } = b;
    const hips = kept[0];
    const chest = kept[1];
    const head = kept[2];
    for (let i = 0; i < 4; i++) q[hips * 4 + i] = m.q[i];
    const belly = p.does === "lie" && p.back === 0 && pick(own, 31) < 0.3;
    if (p.does === "lie") layDown(p, own, belly);
    b.from(chest, hips, m.q, 4);
    b.from(head, chest, m.q, 8);
    let hx = h[0];
    let hy = h[1];
    let hz = h[2];
    if (seated) hx = hz = 0;
    if (p.does === "lie") {
      // In a bed with a raised back he sits further up, where it bends.
      hx = 0;
      hz = (p.back > 0 ? -0.1 : 0.2) * size;
      hy = 0.115 * size - hz * Math.tan(p.slope);
    }
    if (rail) {
      hz = -0.14 * size;
      hy -= 0.03 * size;
    }
    if (kneel) {
      hy = 0.5 * f.leg;
      hz = -0.06;
      hx = 0;
    }
    if (!seated && !kneel && p.does !== "walk" && p.does !== "lie" && s.bow > 0.1) {
      hz -= 0.16 * Math.sin(s.bow * 0.55) * size;
      hy -= 0.05 * s.bow * size;
    }
    hy -= w.dip * s.busyOn;
    if (mood === "startled" && !seated && p.does !== "lie") hy += 0.05 * Math.sin(Math.PI * clamp(p.k * 3.2, 0, 1)) * (calm ? 0 : 1);
    if (mood === "cheer" && !seated && p.does !== "lie" && !calm) hy += 0.06 * Math.abs(Math.sin(p.k * Math.PI * 3)) * show;
    P[hips * 3] = hx;
    P[hips * 3 + 1] = hy;
    P[hips * 3 + 2] = hz;
    looking(f, p, s, dt, calm, hips, chest, head, t);
    b.half(f.at.spine, hips, chest, 0.52);
    b.place(f.at.spine);
    b.place(chest);
    b.half(f.at.neck, chest, head, 0.46);
    b.place(f.at.neck);
    b.place(head);

    // ---- arms and legs as the clip has them
    for (let j = 3; j < JOINTS; j++) b.from(kept[j], kept[HANGS[j]], m.q, j * 4);
    for (let j = 3; j < JOINTS; j++) b.place(kept[j]);

    legs(f, p, s, dt, size, seat, own, t, kneel, rail);

    // ---- and where the hands have to be
    const armsL = f.arms[0];
    const armsR = f.arms[1];
    w.shoulder = (P[armsL.a * 3 + 1] + P[armsR.a * 3 + 1]) / 2;
    w.head = P[head * 3 + 1];
    w.headZ = P[head * 3 + 2];
    w.eyes = w.head + (f.eyes - f.rest[head * 3 + 1]);
    w.chest = P[chest * 3 + 1];
    w.hips = P[hips * 3 + 1];
    if (p.does === "lie" || s.lean > 0.1) {
      const g = f.at.spine;
      b.spin(chest, 0, 0, 1);
      w.front[0] = b.x;
      w.front[1] = b.y;
      w.front[2] = b.z;
      b.spin(g, 0, 0.03 * w.size, 0.135 * w.size);
      w.belly[0] = P[g * 3] + b.x;
      w.belly[1] = P[g * 3 + 1] + b.y;
      w.belly[2] = P[g * 3 + 2] + b.z;
      b.spin(head, 0, 0.055 * w.size, -0.085 * w.size);
      w.nape[0] = P[head * 3] + b.x;
      w.nape[1] = P[head * 3 + 1] + b.y;
      w.nape[2] = P[head * 3 + 2] + b.z;
    }
    resetArms();
    if (rail && s.busy === "") railing(w);
    else if (s.busy) handsFor(s.busy, w);
    if (mood === "clap") {
      const x = 0.035 + 0.085 * Math.abs(Math.sin(p.k * p.k * 3 + p.k * 30 * (0.9 + 0.2 * pick(own, 14))));
      for (const i of [0, 1] as const) {
        const a = w.arms[i];
        const sign = i ? -1 : 1;
        a.on = mix(a.on * s.busyOn, 1, show);
        a.x = sign * x;
        a.y = w.shoulder - 0.2 * w.size;
        a.z = w.headZ + 0.27 * w.size;
        a.way = [sign * -0.25, 0.8, 0.55];
        a.back = [sign, 0.1, 0.1];
        a.turn = 1;
        a.curl = 8;
        a.pole = [sign * 0.7, -0.8, -0.1];
      }
      armL = armR = 1;
    } else if (mood === "wince" && !w.arms[0].on) {
      const a = w.arms[1];
      a.on = show * 0.9;
      a.x = -0.03;
      a.y = w.head + 0.1 * w.size;
      a.z = w.headZ + 0.13 * w.size;
      a.curl = 20;
      armR = 1;
    } else if (mood === "startled" && !w.arms[0].on) {
      for (const i of [0, 1] as const) {
        const a = w.arms[i];
        const sign = i ? -1 : 1;
        a.on = show * 0.8;
        a.x = sign * 0.26;
        a.y = w.shoulder - 0.08;
        a.z = w.headZ + 0.28;
        a.curl = -5;
      }
      armL = armR = 1;
    }
    for (const i of [0, 1] as const) {
      const a = w.arms[i];
      const l = f.arms[i];
      const free = (i ? armR : armL) * (mood === "clap" || mood === "wince" || mood === "startled" || (rail && s.busy === "") ? 1 : s.busyOn);
      const on = a.on * free;
      const g = i * 4;
      const hand = s.hands;
      // From where the hand is by the clip, so much of the way to where it should be; and the way there is never jumped.
      const c0 = l.c * 3;
      const quick = s.fresh || hand[g + 3] < 0.01 ? 1 : 1 - Math.exp(-(a.quick || 14) * dt);
      hand[g] += (a.x - hand[g]) * quick;
      hand[g + 1] += (a.y - hand[g + 1]) * quick;
      hand[g + 2] += (a.z - hand[g + 2]) * quick;
      hand[g + 3] = on;
      if (on > 0.004) {
        const x = mix(P[c0], hand[g], on);
        const y = mix(P[c0 + 1], hand[g + 1], on);
        const z = mix(P[c0 + 2], hand[g + 2], on);
        const sign = i ? -1 : 1;
        const [px, py, pz] = a.pole ?? (i ? POLE_R : POLE_L);
        b.reach(l, x, y, z, px, py, pz);
        if (a.turn > 0) b.hand(i, a.way[0], a.way[1], a.way[2], a.back[0], a.back[1], a.back[2], a.turn * on);
        else {
          // Straight on from the arm.
          b.half(l.c, l.b, l.c, 1 - on * 0.85);
        }
        void sign;
      }
      fingers(f, i, mix(p.does === "walk" || p.does === "stand" ? 26 : 18, a.curl, on));
    }

    between(f, p, t, dt, s);
    s.fresh = false;
  }

  /** What he does when his place does not say: another thing every half a minute, and most of the time nothing. */
  function ownWay(p: Person, t: number): Busy | Idle | "" {
    if (p.busy && p.busy !== "talk" && p.busy !== "listen" && p.busy !== "phone") return p.busy;
    const x = pick(p.own, Math.floor(t / 26), 21);
    if (p.does === "lie") {
      if (p.back === 0 && pick(p.own, 31) < 0.3) return "pillow";
      return x < 0.3 ? "nape" : x < 0.6 ? "belly" : x < 0.82 ? "one" : "sides";
    }
    if (p.does === "sit" && p.back > 0.2) return x < 0.35 ? "nape" : x < 0.7 ? "belly" : "thighs";
    if (p.busy) return "";
    if (p.speaks > 0.2) return "";
    if (p.does === "stand") return x < 0.24 ? "hips" : x < 0.42 ? "crossed" : x < 0.6 ? "behind" : "";
    if (p.does === "straddle") return x < 0.62 ? "deck" : "thighs";
    if (p.does === "sit") return p.desk > 0 ? "cup" : p.seat < 0.25 ? "knees" : x < 0.3 ? "clasp" : x < 0.42 ? "crossed" : "";
    return "";
  }

  /** On his back, or on his belly; head behind him, feet ahead. */
  function layDown(p: Person, own: number, belly: boolean): void {
    const hips = b.f.kept[0];
    b.q[hips * 4] = 0;
    b.q[hips * 4 + 1] = 0;
    b.q[hips * 4 + 2] = 0;
    b.q[hips * 4 + 3] = 1;
    b.turn(hips, 1, 0, 0, belly ? Math.PI / 2 : -Math.PI / 2 + 0.03 + p.back * 0.72);
    if (belly) b.turn(hips, 0, 1, 0, Math.PI);
    if (p.slope) b.turn(hips, 1, 0, 0, p.slope);
    still(K.chest, 0.75);
    still(K.head, belly ? 1 : 0.4);
    if (p.back > 0) {
      nudge(K.chest, 1, 0, 0, p.back * 0.28);
      nudge(K.head, 1, 0, 0, 0.35);
    }
    if (belly) nudge(K.head, 0, 1, 0, pick(own, 32) < 0.5 ? 1.1 : -1.1);
    for (const j of [K.thigh_L, K.thigh_R, K.shin_L, K.shin_R]) still(j, 0.9);
  }

  function looking(f: Frame, p: Person, s: State, dt: number, calm: boolean, hips: number, chest: number, head: number, t: number): void {
    if (p.does === "lie" && p.heed < 0.01) return;
    const { p: P } = b;
    // Where to: at him or at each other, at what the hands do, or just about.
    let a = 0;
    let e = 0;
    let on = 0;
    const eyes = P[hips * 3 + 1] + (f.rest[head * 3 + 1] - f.rest[hips * 3 + 1]);
    if (work.look && s.busyOn > 0.3) {
      const [x, y, z] = work.look;
      a = Math.atan2(x, z);
      e = Math.atan2(y - eyes, Math.hypot(x, z));
      on = s.busyOn * 0.85;
    } else if (p.does !== "walk" || p.speed < 0.3) {
      const n = Math.floor(t / 4.7);
      const x = pick(p.own, n, 41);
      a = (x - 0.5) * 1.5 * (x > 0.35 && x < 0.65 ? 0.3 : 1);
      e = (pick(p.own, n, 42) - 0.6) * 0.35;
      on = 0.75;
    } else {
      const n = Math.floor(t / 3.3);
      a = pick(p.own, n, 43) < 0.35 ? (pick(p.own, n, 44) - 0.5) * 1.3 : 0;
      e = -0.06;
      on = 0.8;
    }
    if (p.at && p.heed > 0) {
      const dx = (p.at[0] - p.p[0]) / p.tall;
      const dz = (p.at[2] - p.p[2]) / p.tall;
      const y = (p.at[1] - p.p[1]) / p.tall + (p.does === "sit" ? p.seat / p.tall : 0);
      const c = Math.cos(p.yaw);
      const n = Math.sin(p.yaw);
      const lx = dx * c - dz * n;
      const lz = dx * n + dz * c;
      let to = Math.atan2(lx, lz);
      // Right behind him: over the shoulder he has already begun with.
      if (Math.abs(to) > 2.2) to = s.a < 0 ? -1.5 : 1.5;
      const u = clamp(Math.atan2(y - eyes, Math.hypot(lx, lz)), -0.8, 0.9);
      const k = ease(0, 1, p.heed);
      a = mix(a, clamp(to, -1.75, 1.75), k);
      e = mix(e, u, k);
      on = mix(on, 1, k);
    }
    const rate = s.fresh ? 1 : 1 - Math.exp(-(calm ? 2.6 : 5.5) * dt);
    const most = (calm ? 1.6 : 4.2) * dt;
    s.a += s.fresh ? a - s.a : clamp((a - s.a) * rate, -most, most);
    s.e += s.fresh ? e - s.e : clamp((e - s.e) * rate, -most, most);
    s.on += (on - s.on) * rate;
    if (p.does === "lie") {
      b.turn(head, 0, 1, 0, 0);
      return;
    }
    b.spin(head, 0, 0, 1);
    const nowA = Math.atan2(b.x, b.z);
    const nowE = Math.asin(clamp(b.y, -1, 1));
    const da = s.a - nowA * s.on;
    const de = (s.e - nowE) * s.on;
    // The chest goes along, more the further it is.
    const trunk = 0.14 + 0.2 * ease(0.7, 1.6, Math.abs(s.a));
    b.turn(chest, 0, 1, 0, da * trunk);
    b.turn(head, 0, 1, 0, clamp(da, -1.45, 1.45) * (1 - trunk * 0.2));
    const sx = Math.cos(s.a);
    const sz = -Math.sin(s.a);
    b.turn(head, sx, 0, sz, -clamp(de, -0.9, 0.8));
  }

  function legs(f: Frame, p: Person, s: State, dt: number, size: number, seat: number, own: number, t: number, kneel: boolean, rail: boolean): void {
    const { p: P, q } = b;
    const hips = f.kept[0] * 3;
    if (p.does === "edge") return;
    if (p.does === "straddle") {
      // Either side of the board, down into the water: they tread it, slowly, and that is how he turns.
      for (const i of [0, 1] as const) {
        const l = f.legs[i];
        const sign = i ? -1 : 1;
        const a = t * 1.5 + i * 2.3;
        b.reach(l, sign * (0.33 + 0.03 * Math.cos(a)) * size, (-0.36 + 0.03 * Math.sin(a)) * size, (0.2 + 0.07 * Math.sin(a)) * size, sign * 1.1, 0.75, 1);
        const g = l.c * 4;
        q[g] = Math.sin(0.3);
        q[g + 1] = q[g + 2] = 0;
        q[g + 3] = Math.cos(0.3);
        b.turn(l.c, 0, 1, 0, sign * 0.35);
        const toe = f.at[i ? "toe_R" : "toe_L"];
        b.copy(toe, l.c);
        b.place(toe);
      }
      return;
    }
    if (p.does === "lie") {
      if (p.back === 0 && pick(own, 31) < 0.3) return;
      // Long and flat, one knee up now and then, and the toes fall outwards.
      const up1 = Math.floor(t / 34 + own) % 4;
      const long = f.leg * 0.975;
      for (const i of [0, 1] as const) {
        const l = f.legs[i];
        const sign = i ? -1 : 1;
        const bent = up1 === i + 1;
        const z = P[hips + 2] + long * (bent ? 0.52 : 1);
        b.reach(l, sign * (bent ? 0.12 : 0.13) * size, (bent ? f.ankle : 0.075 * size) - z * Math.tan(p.slope), z, sign * 0.12, 1, 0);
        const g = l.c * 4;
        const a = bent ? 0.05 : -1.05;
        q[g] = Math.sin(a / 2);
        q[g + 1] = q[g + 2] = 0;
        q[g + 3] = Math.cos(a / 2);
        b.turn(l.c, bent ? 0 : 0, bent ? 1 : 0, bent ? 0 : 1, sign * (bent ? 0.1 : -0.42));
        const toe = f.at[i ? "toe_R" : "toe_L"];
        b.copy(toe, l.c);
        b.place(toe);
      }
      return;
    }
    if (p.does === "sit" || kneel || rail || s.bow > 0.12) {
      // Feet on the floor where they are, whatever the hips do.
      const k = p.does === "sit" ? s.k : 1;
      const one = Math.floor(t / 19 + own) % 3;
      for (const i of [0, 1] as const) {
        const l = f.legs[i];
        const sign = i ? -1 : 1;
        let x = sign * 0.105 * size;
        let y = f.ankle;
        let z: number;
        let pitch = 0;
        let out = sign * 0.14;
        let px = sign * 0.16;
        let py = 0.7;
        const pz = 1;
        if (p.does === "sit") {
          const far = p.feet / p.tall;
          z = far - 0.03 + (one === 1 ? (i ? 0.1 : -0.07) : one === 2 ? (i ? -0.06 : 0.09) : 0) * size;
          if (seat > 0.62) {
            // On a stool: the feet on its rung.
            y = seat - 0.42 * size + f.ankle;
            z = 0.2 * size;
          }
          if (seat < 0.2) {
            z = (0.56 + (i ? 0.05 : -0.02)) * size;
            py = 1.6;
          }
          x = sign * (one === 1 ? 0.13 : 0.115) * size;
        } else if (kneel) {
          const left = pick(own, 51) < 0.5 === (i === 0);
          if (left) z = 0.3 * size;
          else {
            z = -0.36 * size;
            y = 0.13 * size;
            pitch = 1.25;
            py = -1;
            px = sign * 0.05;
          }
        } else z = (rail ? 0.02 : -0.02) + (i ? 0.06 : -0.05) * size;
        const c = l.c * 3;
        b.reach(l, mix(P[c], x, k), mix(P[c + 1], y, k), mix(P[c + 2], z, k), px, py, pz);
        // Flat on the floor, toes a little out.
        const toe = f.at[i ? "toe_R" : "toe_L"];
        const g = l.c * 4;
        out *= 0.5;
        q[g] = Math.sin(pitch / 2);
        q[g + 1] = 0;
        q[g + 2] = 0;
        q[g + 3] = Math.cos(pitch / 2);
        b.turn(l.c, 0, 1, 0, out);
        b.copy(toe, l.c);
        if (pitch > 0) b.turn(toe, 1, 0, 0, -0.9);
        b.place(toe);
      }
      return;
    }
    // On his feet: the lower of the two is on the ground, however long his legs are.
    let low = 9;
    for (const i of [0, 1] as const) {
      const c = f.legs[i].c;
      const toe = f.at[i ? "toe_R" : "toe_L"];
      b.spin(c, 0, -f.ankle, -0.045 * size);
      low = Math.min(low, P[c * 3 + 1] + b.y, P[toe * 3 + 1] - f.rest[toe * 3 + 1]);
    }
    s.low += (low - s.low) * (s.fresh ? 1 : Math.min(1, 16 * dt));
    if (p.mood === "startled" || p.mood === "cheer") return;
    const d = clamp(s.low, -0.12, 0.12);
    // Everything goes down by that much. The arms are placed already: they come along.
    for (let i = 0; i < f.n; i++) P[i * 3 + 1] -= d;
    void hips;
  }

  /** The arms on the rail he looks out over. */
  function railing(w: Work): void {
    for (const i of [0, 1] as const) {
      const sign = i ? -1 : 1;
      const a = w.arms[i];
      a.on = 1;
      a.x = sign * -0.02;
      a.y = w.desk + 0.055;
      a.z = w.at + 0.02 + (i ? 0.045 : 0);
      a.way = [-sign, 0, 0.15];
      a.back = [0, 1, 0.1];
      a.turn = 0.9;
      a.pole = [sign, 0.1, 0.1];
      a.curl = 25;
    }
  }

  function fingers(f: Frame, i: 0 | 1, curl: number): void {
    const s = i ? "R" : "L";
    const palm = f.palms[i];
    const hand = f.arms[i].c;
    const g = f.at[`fingers_${s}`];
    b.copy(g, hand);
    b.bend(g, palm.fold, -curl * DEG);
    const tips = f.has(`fingertips_${s}`);
    if (tips >= 0) {
      b.copy(tips, g);
      b.bend(tips, palm.fold, -clamp(curl * 1.15, 0, 95) * DEG);
    }
    const pinky = f.has(`pinky_${s}`);
    if (pinky >= 0) b.copy(pinky, g);
    const thumb = f.has(`thumb_${s}`);
    const way = f.thumbs[i];
    if (thumb >= 0 && way) {
      b.copy(thumb, hand);
      b.bend(thumb, way, clamp(curl / 90, 0, 1) * 40 * DEG);
    }
  }

  /** The bones in between, his face, his hair: as they follow from the rest. */
  function between(f: Frame, p: Person, t: number, dt: number, s: State): void {
    const hips = f.kept[0];
    const head = f.kept[2];
    for (const i of [0, 1] as const) {
      const n = i ? "R" : "L";
      const arm = f.arms[i];
      const leg = f.legs[i];
      const clav = f.at[`clavicle_${n}`];
      b.half(f.at[`shoulder_${n}`], clav, arm.a, 0.5);
      b.half(f.at[`elbow_${n}`], arm.a, arm.b, 0.5);
      twisted(f.at[`twist_${n}`], arm.b, arm.c, arm.d2);
      const upper = f.has(`armtwist_${n}`);
      if (upper >= 0) b.copy(upper, arm.a);
      b.half(f.at[`seat_${n}`], hips, leg.a, 0.5);
      b.half(f.at[`knee_${n}`], leg.a, leg.b, 0.5);
      b.copy(f.at[`cuff_${n}`], leg.a);
    }
    // A blink every few seconds, and the mouth when he says something.
    const n = Math.floor(t / 3.4);
    const shut = p.does === "lie" ? 1 : Math.max(0, 1 - Math.abs(t - n * 3.4 - 0.2 - 2.6 * pick(p.own, n, 61)) / 0.075);
    const jaw = f.has("jaw");
    if (jaw >= 0) {
      b.copy(jaw, head);
      b.bend(jaw, ACROSS, (p.speaks * (4 + 5 * Math.sin(t * 17) * Math.sin(t * 5.3)) + (p.mood === "cheer" || p.mood === "laugh" ? 11 * s.mood : p.mood === "startled" ? 9 * s.mood : 0)) * DEG);
    }
    for (const n2 of ["L", "R"] as const) {
      const eye = f.has(`eye_${n2}`);
      if (eye >= 0) {
        b.copy(eye, head);
        const want = p.at && p.heed > 0.2 ? clamp(eyesTo(p, s), -0.42, 0.42) : (pick(p.own, Math.floor(t / 1.9), 62) - 0.5) * 0.22;
        b.bend(eye, UPWARD, want);
      }
      const lid = f.has(`lid_${n2}`);
      if (lid >= 0) {
        b.copy(lid, head);
        if (shut > 0) b.bend(lid, ACROSS, shut * f.shut * DEG);
      }
      for (const x of ["brow", "mouth"] as const) {
        const i = f.has(`${x}_${n2}`);
        if (i >= 0) b.copy(i, head);
      }
    }
    for (const h of ["hair_1", "hair_2", "hair_3"] as const) {
      const i = f.has(h);
      if (i >= 0) {
        const u = f.up[i];
        b.copy(i, u < 0 ? head : u);
        // Hair hangs, whichever way the head is held.
        if (h === "hair_1" && p.does !== "lie") {
          b.spin(head, 0, 0, 1);
          b.turn(i, 1, 0, 0, clamp(b.y, -0.5, 0.5) * 0.5);
        }
      }
    }
    for (const h of ["hem_F", "hem_B"] as const) {
      const i = f.has(h);
      if (i < 0) continue;
      b.copy(i, hips);
      if (p.does === "sit" || p.does === "edge") b.half(i, hips, f.legs[0].a, h === "hem_F" ? 0.75 : 0.2);
    }
    const { order, up, at } = f;
    void at;
    for (let k = 0; k < order.length; k++) {
      const i = order[k];
      if (up[i] >= 0) b.place(i);
    }
    void dt;
  }

  /** What is left for the eyes when the head has not come round yet. */
  function eyesTo(p: Person, s: State): number {
    if (!p.at) return 0;
    const dx = p.at[0] - p.p[0];
    const dz = p.at[2] - p.p[2];
    const to = Math.atan2(dx * Math.cos(p.yaw) - dz * Math.sin(p.yaw), dx * Math.sin(p.yaw) + dz * Math.cos(p.yaw));
    return clamp(to, -1.75, 1.75) - s.a;
  }

  /** Half of the hand's turn about the forearm, and none of its bend. */
  function twisted(i: number, fore: number, hand: number, axis: readonly [number, number, number]): void {
    const { q } = b;
    const a = fore * 4;
    const c = hand * 4;
    // conj(fore) * hand, only what goes about the axis, halved.
    const ax = -q[a];
    const ay = -q[a + 1];
    const az = -q[a + 2];
    const aw = q[a + 3];
    const bx = q[c];
    const by = q[c + 1];
    const bz = q[c + 2];
    const bw = q[c + 3];
    const x = aw * bx + ax * bw + ay * bz - az * by;
    const y = aw * by - ax * bz + ay * bw + az * bx;
    const z = aw * bz + ax * by - ay * bx + az * bw;
    const w = aw * bw - ax * bx - ay * by - az * bz;
    let turn = 2 * Math.atan2(x * axis[0] + y * axis[1] + z * axis[2], w);
    if (turn > Math.PI) turn -= TURN;
    if (turn < -Math.PI) turn += TURN;
    b.copy(i, fore);
    b.bend(i, axis, clamp(turn, -2.4, 2.4) * 0.5);
  }

  return { bones: b, pose, work };
}

const LEFT = maskOf({ L: 1, chest: 0.5 });
const POLE_L = [0.55, -0.75, -0.45] as const;
const POLE_R = [-0.55, -0.75, -0.45] as const;
const ACROSS = [1, 0, 0] as const;
const UPWARD = [0, 1, 0] as const;

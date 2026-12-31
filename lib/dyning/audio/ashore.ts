/**
 * The ear ashore: what hear.ts does for the sea, done for a man with
 * ground under him. One drawn frame in; out come numbers that say what
 * room he stands in, how much of the sea the houses keep from him, how
 * high he is, and how much of the town and the forest reaches him.
 *
 * It asks the walls themselves: two or three rays a frame go out in turn,
 * all round, up, and towards the water, and what they meet is remembered.
 * An island with no walls yet (or none at all) answers from a small table
 * of places instead, so nothing here waits for anything.
 *
 * And it goes over what hear.ts heard: that was written for a man on a
 * board. On foot no water runs under him, the surf stands where it stands
 * and is duller the further in he goes, and the wind grows with the height
 * of the land and not of a camera.
 */
import type { Fabric, Land } from "../land/format";
import type { Touch } from "../land/solid";
import { smooth01 } from "../sea/sea";
import type { Frame, V3 } from "../types";
import { drift, num, type Hearing } from "./hear";
import type { Places } from "./places";

/** The one question asked of the walls (land/solid.ts has the rest). */
export type Walls = { ray(from: V3, dir: V3, far: number, out: Touch, eye?: boolean): boolean };

export type Nearby = {
  /** On foot. */
  foot: boolean;
  /** 0 out on the water, 1 with the island under the ear. */
  land: number;
  /** How far in it is from the sea, m. */
  inland: number;
  /** How much of the sea and the wind is kept from him by what stands between: 0 a beach, 1 a back yard. */
  lee: number;
  /** The room he is in: hard walls close by under an open sky, and a room with a lid on it (an arch, a cave) or as hard as one (an empty pool). 0..1 */
  lane: number;
  hall: number;
  /** Height over the sea, m, and how much of the mountain's wind there is. */
  high: number;
  blow: number;
  /** At the masts: 0..1. */
  mast: number;
  /** The clock of the island, 0..24. */
  hour: number;
  night: number;
  /** People and plates, and where most of them are. */
  town: number;
  townPan: number;
  harbour: number;
  harbourPan: number;
  forest: number;
  /** Where the ears are, which way the right one points (east, south), and where he is. */
  readonly ear: V3;
  east: number;
  south: number;
  readonly man: V3;
  /** How fast he goes through the air, m/s: a fall, a wire. */
  rush: number;
};

export const makeNearby = (): Nearby => ({
  foot: false,
  land: 0,
  inland: 0,
  lee: 0,
  lane: 0,
  hall: 0,
  high: 0,
  blow: 0,
  mast: 0,
  hour: 12,
  night: 0,
  town: 0,
  townPan: 0,
  harbour: 0,
  harbourPan: 0,
  forest: 0,
  ear: [0, 0, 0],
  east: 1,
  south: 0,
  man: [0, 0, 0],
  rush: 0,
});

/** Something that sounds, as it is from here: how far, on which side, how loud, how much of its top is left. */
export type Seat = { away: number; pan: number; vol: number; hz: number };
const seat: Seat = { away: 0, pan: 0, vol: 0, hz: 0 };

/**
 * `reach`: how far off it is half as loud. A thing right beside him is on
 * no side at all. The answer is the same object every time: read it at once.
 */
export function heardFrom(n: Nearby, p: V3, reach: number): Seat {
  const dx = p[0] - n.ear[0];
  const dy = p[1] - n.ear[1];
  const dz = p[2] - n.ear[2];
  const d = Math.hypot(dx, dy, dz);
  seat.away = d;
  seat.pan = d > 1e-3 ? num(((dx * n.east + dz * n.south) / d) * 0.85 * smooth01(0.5, 7, d), -1, 1, 0) : 0;
  seat.vol = 1 / (1 + Math.pow(d / reach, 1.7));
  seat.hz = 1100 + 15000 * Math.exp(-d / 65);
  return seat;
}

/** What people do at which hour: how full the tables are. */
function company(hour: number): number {
  const at = (h: number, w: number) => {
    const d = Math.abs(((hour - h + 36) % 24) - 12);
    return Math.exp(-((d / w) ** 2));
  };
  return Math.min(1, 0.1 + 0.6 * at(12.5, 2.2) + 1 * at(20, 3) + 0.35 * at(9, 1.6) + 0.3 * at(16.5, 2));
}

/** Where they sit and stand, when nobody has said: x, y, z, how many. The bar on the quay, the square, the ice cream, the pool above the town, the village. */
const TABLES: readonly (readonly [number, number, number, number])[] = [
  [124, 3, -69, 1],
  [106, 5, -92, 1],
  [42, 3, -72, 0.6],
  [-20, 24, -188, 0.6],
  [474, 3, -85, 0.6],
];
/** The jetty, the boats on their ropes, the huts on stilts. */
const MOORINGS: readonly (readonly [number, number, number, number])[] = [
  [-92, 1, 14, 1],
  [474, 1, -66, 0.8],
];
/** Under big trees: x, z, how far they go each way, how thick. */
const WOODS: readonly (readonly [number, number, number, number, number])[] = [
  [-220, -180, 125, 85, 1],
  [330, -620, 120, 120, 0.7],
  [60, -285, 150, 60, 0.6],
];
/** Things that stand up into the wind and have wires on them. */
const MASTS: readonly (readonly [number, number, number, number])[] = [
  [-58, 140, -371, 34],
  [-156, 252, -590, 40],
  [-494, 36, -4, 22],
];
/** Without any walls to ask: how the town stands between him and the sea, by its streets. */
const inTown = (x: number, z: number): number => smooth01(-60, -30, x) * (1 - smooth01(178, 205, x)) * smooth01(66, 92, -z) * (1 - smooth01(196, 224, -z));
/** And the rooms one knows by heart: x, y, z, how big, lane, hall. The cave behind the shower, the hotel's empty pool. */
const ROOMS: readonly (readonly [number, number, number, number, number, number])[] = [
  [345, 6.5, -692, 9, 0, 1],
  [-20, 20.5, -183.5, 9, 0.2, 0.75],
];

/** How much a wall gives back. */
const HARD: Record<Fabric, number> = { stone: 1, plaster: 0.95, tile: 1, glass: 0.95, metal: 0.8, wood: 0.55, earth: 0.35, sand: 0.12, cloth: 0.05, leaf: 0.08 };

/** All round him, and up. */
const ROUND = 8;
/** How far a wall still counts, m. */
const FAR = 15;

export type Ashore = {
  /**
   * Listen to one frame, after hear.ts has: `h` is corrected for a man on land, `out` filled in. `h` must be a copy: hear.ts
   * eases many of its numbers from where they were the last time, and what is taken off them here may not come back to it.
   */
  hear(f: Frame, h: Hearing, out: Nearby): Nearby;
  /** The same for a pause: nothing new is heard, but what hear.ts lets lie down is still a man's on land. */
  rest(dt: number, h: Hearing, out: Nearby): Nearby;
  /** Is something in the way between the ears and there? Asks the walls: once for each sound, not each frame. */
  hidden(n: Nearby, p: V3): boolean;
};

/** `places` is what hear.ts made of the map of the sea: it says how far in he is. */
export function createAshore(places: () => Places | null, walls: () => Walls | null, land: () => Land | null): Ashore {
  const touch: Touch = { d: 0, p: [0, 0, 0], n: [0, 1, 0], fabric: "stone", hold: 0 };
  const from: V3 = [0, 0, 0];
  const dir: V3 = [0, 0, 0];
  const toSea = { x: 0, z: 1 };
  /** What each ray met last: how near (1 at his shoulder, 0 nothing) times how hard. */
  const round = new Float32Array(ROUND);
  let roof = 0;
  /** Towards the water, a little up, three ways. */
  const sea = new Float32Array(3);
  let turn = 0;
  let owed = 1;
  let inland = 0;
  let onLand = 0;
  let mastNear = 0;
  let woods = 0;
  let lastX = 1e9;
  let lastZ = 1e9;
  let gust = 0.5;
  let tables: readonly (readonly [number, number, number, number])[] = TABLES;
  let from0: Land | null = null;

  const ease = (v: number, to: number, dt: number, tau: number): number => v + (to - v) * (1 - Math.exp(-dt / tau));

  /** Where people sit is in the land's own list, once it is there. */
  function readLand(l: Land): void {
    from0 = l;
    const crowd = l.spots.filter((s) => s.k === "sit" || s.k === "eat" || s.k === "dance" || s.k === "stand");
    if (crowd.length < 6) return;
    // Gathered into groups of about twenty metres: a table more or less changes nothing.
    const groups: [number, number, number, number][] = [];
    for (const s of crowd) {
      const g = groups.find((q) => Math.hypot(q[0] - s.p[0], q[2] - s.p[2]) < 20 && Math.abs(q[1] - s.p[1]) < 4);
      if (g) {
        g[3]++;
        g[0] += (s.p[0] - g[0]) / g[3];
        g[1] += (s.p[1] - g[1]) / g[3];
        g[2] += (s.p[2] - g[2]) / g[3];
      } else groups.push([s.p[0], s.p[1], s.p[2], 1]);
    }
    groups.sort((a, b) => b[3] - a[3]);
    // Three by themselves say nothing one hears from the street.
    tables = groups.filter((g) => g[3] > 3).slice(0, 24).map((g) => [g[0], g[1], g[2], Math.min(1, (g[3] - 3) / 8)] as const);
  }

  function ask(w: Walls, man: V3): void {
    from[0] = man[0];
    from[1] = man[1] + 1.4;
    from[2] = man[2];
    const i = turn % (ROUND + 4);
    turn++;
    if (i < ROUND) {
      const a = (i / ROUND) * Math.PI * 2 + 0.2;
      dir[0] = Math.sin(a);
      dir[1] = 0;
      dir[2] = Math.cos(a);
      round[i] = w.ray(from, dir, FAR, touch) ? Math.pow(1 - touch.d / FAR, 0.8) * HARD[touch.fabric] : 0;
    } else if (i === ROUND) {
      dir[0] = 0.05;
      dir[1] = 0.998;
      dir[2] = 0.03;
      roof = w.ray(from, dir, FAR, touch) ? Math.pow(1 - touch.d / FAR, 0.6) * HARD[touch.fabric] : 0;
    } else {
      const k = i - ROUND - 1;
      const a = (k - 1) * 0.55;
      const c = Math.cos(a);
      const s = Math.sin(a);
      // Over a fence, not over a house.
      dir[0] = (toSea.x * c - toSea.z * s) * 0.985;
      dir[1] = 0.17;
      dir[2] = (toSea.x * s + toSea.z * c) * 0.985;
      sea[k] = w.ray(from, dir, 60, touch) ? 0.35 + 0.65 * (1 - touch.d / 60) : 0;
    }
  }

  /** What the land does to the sea and to the wind, for somebody standing on it. */
  function correct(h: Hearing, out: Nearby): void {
    if (!out.foot) return;
    const y = out.ear[1];
    // Nothing of a ride is heard by a man on his feet.
    h.rush = h.rail = h.chatter = h.slap = h.tube = h.surge = 0;
    h.riding = false;
    h.flow = 0;
    // His own board, if it comes for him, hums where it is (audio.ts).
    h.jet = 0;
    // Houses between him and the water keep it out, and a roof over his head better still: in there it is behind the wall.
    const open = 1 - Math.max(0.8 * out.lee, 0.85 * out.hall);
    const near = 1 - smooth01(10, 330, inland);
    // From a hill the whole coast is heard again, low and wide.
    const over = 0.35 * smooth01(40, 160, y);
    h.bed *= (0.34 + 0.66 * near) * (0.35 + 0.65 * open);
    h.bedHz = Math.min(h.bedHz, 700 + (900 + 5400 * near * near) * open * open);
    h.far *= (0.45 + 0.55 * near + over) * (0.4 + 0.6 * open);
    h.farHz *= (0.6 + 0.4 * near) * (0.45 + 0.55 * open);
    h.roar *= (0.2 + 0.8 * (1 - smooth01(20, 150, inland))) * open;
    h.roarHz *= 0.5 + 0.5 * open;
    h.foam *= 1 - smooth01(6, 40, inland);
    h.fizz *= 1 - smooth01(6, 40, inland);
    // The fall was mixed for a boat on the lagoon. Right under it, and in the cave behind it, it has to let him hear his feet.
    h.falls *= 0.42 * (1 - 0.25 * out.hall);
    h.wash *= (1 - smooth01(8, 70, inland)) * open;
    h.lap *= 1 - smooth01(8, 45, inland);
    h.swell *= 0.25 * near;
    h.boom *= (0.3 + 0.7 * near) * (0.35 + 0.65 * open);
    h.boomCrack *= open * near;
    // The wind: a breath in a street, a push on the road, all there is on the mountain.
    const falls = Math.pow(Math.min(1, out.rush / 24), 1.5);
    const still = (0.1 + 0.62 * Math.pow(out.blow, 0.8) + 0.18 * out.mast) * (1 - 0.72 * out.lee * (1 - 0.6 * out.blow));
    h.wind = (still * (0.55 + 0.75 * gust) + 0.6 * falls) * (1 - h.under);
    h.windHz = 300 + 210 * out.blow + 170 * gust + 480 * falls;
    h.whistle = Math.max(0.75 * out.mast * smooth01(0.3, 0.9, gust), 0.5 * smooth01(12, 26, out.rush), 0.3 * out.blow * smooth01(0.55, 1, gust)) * (1 - h.under);
    // Trees where there are trees.
    h.leaves = (0.2 + 0.8 * Math.pow(gust, 1.6)) * Math.max(0.3 * (1 - out.lee), out.forest) * (1 - 0.7 * smooth01(170, 240, y));
    h.landPan *= 1 - out.land * 0.8;
    // They sit in the trees, and few of them on a roof or in the wind up there.
    const green = Math.max(0.45, out.forest) * (1 - 0.45 * inTown(out.ear[0], out.ear[2])) * (1 - 0.8 * out.blow);
    // A roof keeps them out as well.
    const under = 1 - 0.6 * out.hall;
    h.birds *= (0.35 + 0.9 * green) * under;
    h.insects *= (0.4 + 0.75 * green) * under;
    h.leaves *= under;
    h.frogs *= 0.25 + 1.1 * out.forest;
    h.echo = 0.1 + 0.25 * out.blow + 0.3 * out.forest;
  }

  return {
    rest(dt, h, out) {
      out.rush = ease(out.rush, 0, dt, 0.3);
      correct(h, out);
      return out;
    },

    hear(f, h, out) {
      const l = land();
      if (l && l !== from0) readLand(l);
      const dt = num(f.dt, 0, 0.1, 0.016);
      const { camera, man } = f;
      const fx = num(camera.forward[0], -1, 1, 0);
      const fz = num(camera.forward[2], -1, 1, 0);
      const fl = Math.hypot(fx, fz);
      if (fl > 0.05) {
        out.east = -fz / fl;
        out.south = fx / fl;
      }
      for (let i = 0; i < 3; i++) {
        out.ear[i] = num(camera.pos[i], -1e5, 1e5, 0);
        out.man[i] = num(man.pos[i], -1e5, 1e5, 0);
      }
      out.foot = f.mode === "foot";
      out.night = h.night;
      out.hour = num(f.day, 0, 1, 0.5) * 24;
      const [x, y, z] = out.ear;

      // ── Where on the island ──
      owed += dt;
      if (owed > 0.2 || Math.hypot(x - lastX, z - lastZ) > 12) {
        owed = 0;
        lastX = x;
        lastZ = z;
        const map = places();
        inland = map ? map.inland(out.man[0], out.man[2], toSea) : out.foot ? 40 : 0;
        // On the water by a jetty he hears the jetty; two hundred metres out he does not.
        onLand = out.foot ? 1 : 1 - smooth01(20, 260, h.landAway);
        mastNear = 0;
        for (const [mx, my, mz, r] of MASTS) mastNear = Math.max(mastNear, 1 / (1 + Math.pow(Math.hypot(mx - x, my - y, mz - z) / r, 2.2)));
        woods = 0;
        for (const [wx, wz, rx, rz, thick] of WOODS) woods = Math.max(woods, thick * (1 - smooth01(0.75, 1.25, Math.hypot((x - wx) / rx, (z - wz) / rz))));
        const busy = company(out.hour);
        let all = 0;
        let side = 0;
        for (const [tx, ty, tz, many] of tables) {
          const s = heardFrom(out, [tx, ty, tz], 13);
          const v = many * s.vol;
          all += v * v;
          side += v * v * s.pan;
        }
        out.town = busy * Math.min(1, Math.sqrt(all));
        out.townPan = all > 1e-9 ? side / all : 0;
        all = 0;
        side = 0;
        for (const [tx, ty, tz, many] of MOORINGS) {
          const s = heardFrom(out, [tx, ty, tz], 16);
          const v = many * s.vol;
          all += v * v;
          side += v * v * s.pan;
        }
        out.harbour = Math.min(1, Math.sqrt(all));
        out.harbourPan = all > 1e-9 ? side / all : 0;
      }
      out.land = ease(out.land, onLand, dt, 0.4);
      out.inland = inland;
      out.mast = mastNear;
      out.forest = ease(out.forest, woods, dt, 0.8);
      out.high = y;

      // ── The room he is in ──
      const w = out.foot ? walls() : null;
      let lane = 0;
      let hall = 0;
      let lee = 0;
      if (w) {
        // All the way round in a fifth of a second, whatever the screen's pace.
        for (let i = 0; i < (dt > 0.022 ? 2 : 1); i++) ask(w, out.man);
        // Two walls that look at each other make an echo; one alone only answers.
        let pair = 0;
        let sum = 0;
        for (let i = 0; i < ROUND / 2; i++) {
          pair = Math.max(pair, Math.sqrt(round[i] * round[i + ROUND / 2]));
          sum += round[i] + round[i + ROUND / 2];
        }
        const shut = sum / ROUND;
        lane = Math.min(1, 0.35 * shut + 1.05 * pair * (1 - 0.6 * roof));
        hall = Math.min(1, 1.5 * roof * Math.min(1, 0.25 + 1.6 * shut) + 0.9 * smooth01(0.42, 0.72, shut));
        lee = (sea[0] + 2 * sea[1] + sea[2]) / 4;
      } else if (out.foot) {
        lane = 0.4 * inTown(x, z);
        lee = 0.55 * inTown(x, z);
      }
      if (out.foot) {
        for (const [rx, ry, rz, r, a, b] of ROOMS) {
          const near = 1 - smooth01(0.6, 1.3, Math.hypot(rx - out.man[0], (ry - out.man[1]) * 1.4, rz - out.man[2]) / r);
          lane = Math.max(lane, a * near);
          hall = Math.max(hall, b * near);
        }
      }
      out.lane = ease(out.lane, lane, dt, 0.25);
      out.hall = ease(out.hall, hall, dt, 0.22);
      out.lee = ease(out.lee, lee, dt, 0.6);

      // ── What that does to the sea and the wind ──
      out.rush = out.foot ? Math.hypot(num(man.vel[0], -60, 60), num(man.vel[1], -60, 60), num(man.vel[2], -60, 60)) : 0;
      gust = drift(num(f.time, 0, 1e9), 0.6, 2.2);
      out.blow = smooth01(18, 235, y);
      correct(h, out);
      return out;
    },

    hidden(n, p) {
      const w = walls();
      if (!w) return false;
      dir[0] = p[0] - n.ear[0];
      dir[1] = p[1] - n.ear[1];
      dir[2] = p[2] - n.ear[2];
      const d = Math.hypot(dir[0], dir[1], dir[2]);
      if (d < 1.5) return false;
      for (let i = 0; i < 3; i++) dir[i] /= d;
      from[0] = n.ear[0];
      from[1] = n.ear[1];
      from[2] = n.ear[2];
      return w.ray(from, dir, d - 0.8, touch, true);
    },
  };
}

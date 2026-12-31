/**
 * The listener: one drawn frame of the world in, what each layer of the
 * sound should be doing out. Nothing here makes a sound or knows that
 * WebAudio exists; graph.ts turns the numbers into sound, and a test can
 * read them.
 *
 * Levels run from 0 to about 1 and say how much of a thing there is, not
 * how many decibels. Where a thing comes quickly and leaves slowly (foam goes on
 * hissing long after its wave) the memory of it is kept here; the last
 * smoothing, against clicks, is the graph's.
 */
import type { Frame } from "../types";
import { smooth01 } from "../sea/sea";
import { PLACES } from "../content/places";
import { makeFarSurf, makeShore, readPlaces, type Places } from "./places";
import type { World } from "../sea/field";

export type Hearing = {
  // ── The sea ──
  /** The weight of a swell going by, more felt than heard. */
  swell: number;
  /** The lip that is breaking nearest: how loud, how bright (Hz), where, and how much floor it has. */
  roar: number;
  roarHz: number;
  roarPan: number;
  roarDepth: number;
  /** The lip coming down, section by section: 1 as one lands, dying away until the next. */
  surge: number;
  /** White water around the board, and the crackle it leaves behind. */
  foam: number;
  fizz: number;
  /** A small wave going up the sand and hissing back. */
  wash: number;
  /** Small water with nothing to do: the lagoon, a lee shore. */
  lap: number;
  /** The beach and the reef behind everything: a recording that breathes by itself, so it only says how near they are. */
  bed: number;
  bedHz: number;
  /** All the surf of the island that is not here. */
  far: number;
  farHz: number;
  farPan: number;
  // ── The ride ──
  /** Water going by under the board. */
  rush: number;
  rushHz: number;
  rushRate: number;
  /** The rail throwing spray, and on which side. */
  rail: number;
  railHz: number;
  railPan: number;
  chatter: number;
  chatterHz: number;
  jet: number;
  jetHz: number;
  // ── The air ──
  wind: number;
  windHz: number;
  whistle: number;
  // ── Rooms ──
  /** Inside the wave. */
  tube: number;
  /** How long he has been: 0 when it closes, 1 when he has settled in there. */
  stay: number;
  /** Under water. */
  under: number;
  /** Knocked silly: everything steps back. */
  hush: number;
  /** How much the land answers. */
  echo: number;
  /** How far off the nearest land is, m: 0 on it, 2000 where nobody knows. */
  landAway: number;
  // ── The island ──
  leaves: number;
  insects: number;
  /** The waterfall in the crater. */
  falls: number;
  fallsPan: number;
  /** How keen the birds and the frogs are, and where they sit. */
  birds: number;
  frogs: number;
  landPan: number;
  // ── For the music ──
  night: number;
  /** On a wave, and how well it is going. */
  riding: boolean;
  flow: number;
  // ── Once ──
  /** A lip landed: loudness (0: none), how far off, m, where, and how sharp the crack. */
  boom: number;
  boomAway: number;
  boomPan: number;
  boomCrack: number;
  /** The hull slapped a bump. */
  slap: number;
};

export function makeHearing(): Hearing {
  return {
    swell: 0,
    roar: 0,
    roarHz: 600,
    roarPan: 0,
    roarDepth: 0,
    surge: 0,
    foam: 0,
    fizz: 0,
    wash: 0,
    lap: 0,
    bed: 0,
    bedHz: 1500,
    far: 0,
    farHz: 500,
    farPan: 0,
    rush: 0,
    rushHz: 300,
    rushRate: 0.8,
    rail: 0,
    railHz: 3000,
    railPan: 0,
    chatter: 0,
    chatterHz: 10,
    jet: 0,
    jetHz: 146.83,
    wind: 0,
    windHz: 400,
    whistle: 0,
    tube: 0,
    stay: 0,
    under: 0,
    hush: 0,
    echo: 0,
    landAway: 2000,
    leaves: 0,
    insects: 0,
    falls: 0,
    fallsPan: 0,
    birds: 0,
    frogs: 0,
    landPan: 0,
    night: 0,
    riding: false,
    flow: 0,
    boom: 0,
    boomAway: 0,
    boomPan: 0,
    boomCrack: 0,
    slap: 0,
  };
}

/** A number that is a number, inside the range given. The picture may send anything; the sound must not break. */
export const num = (v: number, lo: number, hi: number, or = lo): number => (Number.isFinite(v) ? Math.min(hi, Math.max(lo, v)) : or);

/** Closer to `to`, over `up` seconds when it is above and `down` when it is below. */
const ease = (v: number, to: number, dt: number, up: number, down: number): number => v + (to - v) * (1 - Math.exp(-dt / (to > v ? up : down)));

/** Weather: a slow wander between 0 and 1 that never repeats in a lifetime of listening. */
export function drift(t: number, speed: number, seed: number): number {
  const a = t * speed;
  const v = Math.sin(a * 0.731 + seed) + 0.7 * Math.sin(a * 1.297 + seed * 2.7) + 0.45 * Math.sin(a * 2.113 + seed * 5.1);
  return 0.5 + v / 4.3;
}

/** A throw of the dice that comes out the same every time: 0..1 for every whole number. */
const toss = (n: number): number => {
  const v = Math.sin(n * 127.1 + 11.7) * 43758.5453;
  return v - Math.floor(v);
};

/**
 * A lip does not pour, it comes down in sections: one leans over, lands, and
 * churns on while the next leans over. `n` counts them; how hard each lands,
 * and how long after the last, is its own.
 */
export function section(n: number): number {
  let v = 0;
  for (let i = Math.floor(n); i > n - 4; i--) {
    const since = n - i - 0.7 * toss(i);
    if (since > 0) v = Math.max(v, (0.4 + 0.6 * toss(i + 0.5)) * Math.min(1, since / 0.05) * Math.exp(-2.3 * since));
  }
  return v;
}

/** How loud a lip of `size` metres is at `d` metres: a giant is louder, and carries further. */
export function lipLoudness(size: number, d: number): number {
  const s = num(size, 0, 16);
  const own = (0.12 + 0.88 * Math.pow(s / 13, 0.75)) * smooth01(0.4, 1.4, s);
  const reach = 7 + 1.9 * s;
  return Math.min(1, own / (1 + Math.pow(num(d, 0, 1e6, 1e6) / reach, 1.5)));
}

/** How bright it is there, Hz: air keeps the top of a sound for itself. */
export function lipBrightness(size: number, d: number): number {
  const s = num(size, 0, 16);
  return 280 + 4600 * Math.exp(-num(d, 0, 1e6, 1e6) / (28 + 6 * s));
}

/** The waterfall that comes down into the crater: the one place on the island with a sound of its own. */
const SHOWER = PLACES.find((p) => p.id === "duschen") ?? { x: 346, z: -694 };

/** 0 by day, 1 by night, with a dusk and a dawn between (`Frame.day`). */
export const nightOf = (day: number): number => {
  const d = num(day, 0, 1, 0.5);
  return Math.min(1, 1 - smooth01(0.2, 0.28, d) + smooth01(0.76, 0.84, d));
};

export type Ear = {
  /** Listen to one frame. `out` is filled in and returned. */
  hear(f: Frame, out: Hearing): Hearing;
  /** The game has stopped sending frames (a pause): the ride lies down, the sea goes on without it. */
  rest(dt: number, out: Hearing): Hearing;
  /** What the map of the sea says about surf and shores: null until there is one. */
  readonly places: Places | null;
  /** Read a little more of that map, for at most `ms`. Whatever is left of it when the first frame comes is read then. */
  prepare(ms: number): void;
};

/** `world` may come late or never: without it there is no far surf and no shore, and the rest is as it was. */
export function createEar(world: () => World | null): Ear {
  let places: Places | null = null;
  let reading: Generator<void, Places> | null = null;
  function prepare(ms: number): void {
    if (places) return;
    const w = reading ? null : world();
    if (w) reading = readPlaces(w);
    if (!reading) return;
    const from = performance.now();
    do {
      const step = reading.next();
      if (step.done) {
        places = step.value;
        reading = null;
        return;
      }
    } while (performance.now() - from < ms);
  }
  const surf = makeFarSurf();
  const shore = makeShore();

  /** Which way the right ear points: east and south parts. */
  let east = 1;
  let south = 0;
  let riding = 0;
  let rideTime = 0;
  let flow = 0;
  let air = 0;
  let wet = 0;
  let down = 0;
  let roar = 0;
  /** Sections of the lip that have come down, and the last blow. */
  let fallen = 0;
  let surge = 0;
  let foam = 0;
  let fizz = 0;
  let farLevel = 0;
  let farPan = 0;
  let farHz = 500;
  /** How loud the surf is here on the whole (the log of it), over how long that has been listened to, and from where. */
  let usual = 0;
  let listened = 0;
  let atX = 0;
  let atZ = 0;
  let cruise = 0;
  /** Metres of water gone under the board, and how used he is to the sound of it. */
  let trod = 0;
  let used = 0;
  /** How long a pause has lasted, s. */
  let idle = 0;
  let steady = 0;
  let lastBump = 0;
  let sinceSlap = 9;
  let sinceBoom = 9;
  let lastBoom = 0;
  /** The far surf is a sum over the whole coast: twenty times a second is enough. */
  let owed = 1;

  return {
    get places() {
      return places;
    },
    prepare,

    hear(f, out) {
      prepare(Infinity);
      const dt = num(f.dt, 0, 0.1, 0.016);
      const t = num(f.time, 0, 1e9);
      idle = 0;
      const { rider, wave, camera } = f;
      const pose = rider.pose;

      // The ears are the camera's.
      const fx = num(camera.forward[0], -1, 1, 0);
      const fz = num(camera.forward[2], -1, 1, 0);
      const fl = Math.hypot(fx, fz);
      if (fl > 0.05) {
        east = -fz / fl;
        south = fx / fl;
      }
      const cx = num(camera.pos[0], -1e5, 1e5, 0);
      const cy = num(camera.pos[1], -100, 1000, 3);
      const cz = num(camera.pos[2], -1e5, 1e5, 0);

      const speed = num(pose.speed, 0, 40);
      const over = num(Math.hypot(rider.vel[0], rider.vel[1], rider.vel[2]), 0, 45);
      const fast = smooth01(0, 1, (speed - 0.4) / 23);
      const fell = pose.mode === "fall";
      const flies = pose.mode === "air";
      const on = wave.riding && !fell;
      riding = ease(riding, on ? 1 : 0, dt, 0.45, 1.1);
      rideTime = on ? rideTime + dt : 0;
      air = ease(air, flies ? 1 : 0, dt, 0.07, 0.05);
      wet = ease(wet, flies || fell ? 0 : 1, dt, 0.03, 0.03);
      down = ease(down, fell ? 1 : 0, dt, 0.12, 0.9);

      const H = num(wave.H, 0, 20);
      const B = num(wave.B, -1, 5, -1);
      const sigma = num(wave.sigma, -9, 9, 9);

      // ── Rooms ──
      const tube = num(Math.max(num(wave.barrel, 0, 1), num(pose.barrel, 0, 1)), 0, 1);
      // Shut in slowly enough to notice, let out like a door.
      out.tube = ease(out.tube, tube, dt, 0.14, 0.07);
      const sunk = num(camera.under, 0, 1);
      out.stay = ease(out.stay, tube, dt, 5, 0.5);
      out.under = ease(out.under, Math.max(sunk, fell ? 0.8 : 0), dt, 0.05, 0.14);
      out.hush = down;
      const clear = (1 - out.tube) * (1 - out.under);

      // ── The near lip ──
      const lip = lipLoudness(wave.lipSize, wave.lipDistance);
      const tall = num(wave.lipSize, 0, 16);
      // A tall lip takes longer to fall.
      fallen += dt / (0.85 + 0.32 * Math.sqrt(tall));
      surge = Math.max(surge * Math.exp(-dt / 0.45), section(fallen));
      // From far off the sections run together.
      const each = Math.exp(-num(wave.lipDistance, 0, 1e6, 1e6) / 160);
      // Between two of them there is hardly any roar at all: a wave that never draws breath is a hose.
      roar = ease(roar, lip * (1 - each * (0.9 - 1.5 * surge)), dt, 0.06, 0.18);
      out.surge = surge;
      out.roar = roar;
      out.roarHz = lipBrightness(wave.lipSize, wave.lipDistance) * (1 - each * (0.55 - 1.25 * surge)) * (0.88 + 0.24 * drift(t, 1.3, 4.4));
      out.roarDepth = tall / 13;

      // ── All the other lips, and the land ──
      owed += dt;
      sinceBoom += dt;
      out.boom = 0;
      if (places && owed > 0.045) {
        places.surf(t, cx, cz, east, south, surf);
        places.shore(t, cx, cz, shore);
        // Out by the giant the surf is forty times what it is behind the island. An ear gets used to a
        // place: what it goes on hearing is each wave, against how loud it usually is here. So the place
        // is squeezed and the wave is not, and with every wave the sound opens and closes again.
        const loud = Math.log(surf.loud + 1e-5);
        if (Math.hypot(cx - atX, cz - atZ) > 60) listened = 0;
        atX = cx;
        atZ = cz;
        listened = Math.min(14, listened + owed);
        usual += (loud - usual) * Math.min(1, owed / listened);
        const wave = Math.min(1.1, Math.max(-1.6, loud - usual));
        const heard = 0.28 * Math.exp(0.45 * (usual + 2.9) + 1.7 * wave);
        // However loud it gets over there, it is over there: the lip beside him keeps the top to itself.
        farLevel = heard / (1 + 1.3 * heard);
        farPan = surf.pan;
        farHz = (260 + 1700 * Math.exp(-surf.away / 260)) * Math.exp(0.6 * wave);
        owed = 0;
        if (surf.boom > 0) {
          const h = surf.boom;
          const d = surf.boomAway;
          // Thunder carries: this falls off more slowly than the roar does.
          const loud = Math.pow(h / 13, 0.85) / (1 + Math.pow(d / (12 + 3 * h), 1.2));
          // Up close every section that comes down is heard, and a tall one takes its time. From afar only a giant is,
          // and not every time.
          const wait = loud > 0.2 ? 0.8 + 0.12 * h : 2.4 + 2.2 * drift(t, 3.1, 7);
          if (loud > 0.05 && (sinceBoom > wait || loud > lastBoom * 2.2)) {
            out.boom = Math.min(1, loud);
            out.boomAway = d;
            out.boomPan = surf.boomX * east + surf.boomZ * south;
            out.boomCrack = smooth01(0.3, 0.8, surf.boomHollow) * Math.exp(-d / 90);
            sinceBoom = 0;
            lastBoom = loud;
            // Near by, what landed is this lip.
            if (loud > 0.2) surge = Math.max(surge, Math.min(1, 0.5 + 0.7 * loud));
          }
        }
      }
      lastBoom *= Math.exp(-dt / 0.8);
      // On a wave the only surf that matters is that wave's.
      out.far = ease(out.far, farLevel * (1 - 0.65 * riding), dt, 0.25, 0.5);
      out.farPan = farPan;
      out.farHz = farHz;
      // By the sand it is a beach; out by the reefs a breath under the rest, on a wave less than that. None of it gets
      // into the crater, and by night it lies lower and lets the crickets be heard.
      const ashore = places ? 1 - smooth01(15, 380, shore.away) : 0;
      const kept = (1 - 0.5 * riding) * (1 - 0.35 * nightOf(f.day)) * (places ? 1 - 0.85 * shore.walled : 1);
      out.bed = ease(out.bed, (0.2 + 0.36 * ashore) * kept, dt, 1.2, 1.2);
      out.bedHz = 1000 + 6500 * ashore * ashore;

      // Where the near lip is. The geography knows, if it is there to ask; on a wave the wave itself
      // says it better: up the face, and behind you along it.
      let lx = places ? surf.toX * surf.sure : 0;
      let lz = places ? surf.toZ * surf.sure : 0;
      const nx = num(wave.nx, -1, 1, 0);
      const nz = num(wave.nz, -1, 1, -1);
      const along = rider.vel[0] * -nz + rider.vel[2] * nx;
      const run = num(along, -30, 30, 0) / 12;
      const up = sigma >= 0 ? -0.8 : 0.8;
      const wx = nx * up - -nz * run;
      const wz = nz * up - nx * run;
      const wl = Math.hypot(wx, wz) + 1e-6;
      const share = places ? riding * 0.7 : 1;
      lx += (wx / wl - lx) * share;
      lz += (wz / wl - lz) * share;
      const lipPan = lx * east + lz * south;
      // Close to, it is not over there: it is all round you.
      const wrap = Math.exp(-num(wave.lipDistance, 0, 1e6, 1e6) / 14);
      // And no two sections land in the same place along it.
      const aside = 0.5 * each * (toss(Math.floor(fallen) + 0.25) - 0.5) * (-nz * east + nx * south);
      out.roarPan = num(lipPan * 0.85 * (1 - 0.45 * wrap) + aside, -1, 1) * (1 - 0.8 * out.tube);

      // ── White water round the board ──
      const white = smooth01(0.9, 2, B) * (1 - smooth01(4.2, 5, B)) * smooth01(0.4, 2.6, H) * Math.exp(-((sigma / 1.8) ** 2));
      foam = ease(foam, Math.max(white, 0.5 * roar), dt, 0.14, white > 0.1 ? 2.2 : 1.1);
      fizz = ease(fizz, Math.max(foam * 0.9, 0.3 * num(rider.spray, 0, 1) * wet), dt, 0.3, 3.5);
      out.foam = foam;
      // Old foam lies in rafts, and he goes through them.
      out.fizz = fizz * (0.3 + 1.2 * drift(trod + 3 * t, 0.33, 12));
      out.wash = ease(out.wash, places ? shore.wash : 0, dt, 0.15, 0.3);

      // ── The swell itself ──
      out.swell = Math.pow(Math.min(1, H / 11), 0.75) * (0.3 + 0.7 * Math.exp(-((sigma / 1.15) ** 2)));
      const calm = 1 - smooth01(0.7, 2.2, H);
      const near = 1 - smooth01(30, 420, places ? shore.away : 600);
      out.lap = calm * (0.4 + 0.6 * near) * (1 - 0.8 * smooth01(2.5, 9, speed)) * wet * (0.7 + 0.3 * drift(t, 1.7, 9));

      // ── The board ──
      const spray = num(rider.spray, 0, 1);
      const press = num(pose.shock, -1, 4, 0);
      // How hard he stands on the water: a turn drives him down on it and it growls, at the top he is light and it whispers.
      const load = num(1 + 0.85 * press + 0.45 * Math.abs(num(pose.turn, -1, 1, 0)), 0.5, 2);
      // No water is glass. It comes in patches some metres long, and the faster he goes the quicker they pass.
      trod = (trod + speed * dt) % 1e5;
      const patch = 0.65 * drift(trod, 0.8, 5) + 0.35 * drift(trod, 2.6, 8);
      const goes = wet * smooth01(0.2, 2.2, speed) * (0.06 + 0.94 * Math.pow(fast, 1.6));
      // A long cruise is the same water for minutes: it steps back and lets the island be heard. On a wave it never does.
      used = ease(used, goes * (1 - riding), dt, 7, 1.5);
      out.rush = goes * load * (0.25 + 1.5 * patch) * (1 - 0.4 * Math.min(1, used / (goes + 0.05)));
      out.rushHz = 250 * Math.pow(2, 3.1 * fast + 0.35 * spray) * Math.pow(load, 0.4) * (0.75 + 0.5 * patch);
      out.rushRate = 0.72 + 1.05 * fast + 0.12 * spray;
      out.rail = wet * Math.pow(spray, 0.85) * (0.3 + 0.7 * fast);
      out.railHz = 2300 + 2300 * fast + 900 * spray;
      // The rider's left is the camera's right when it looks at his face.
      const facing = -rider.forward[2] * east + rider.forward[0] * south;
      out.railPan = rider.spraySide * 0.5 * num(facing, -1, 1, 1);
      // A hard turn presses him down just as a bump does, but it lasts: only what comes suddenly is a bump.
      steady = ease(steady, press, dt, 0.22, 0.22);
      const bump = Math.max(0, press - steady);
      out.chatter = ease(out.chatter, wet * fast * Math.min(1, 0.16 * smooth01(9, 22, speed) + bump * 1.6), dt, 0.03, 0.18);
      out.chatterHz = 9 + 15 * fast;
      sinceSlap += dt;
      out.slap = 0;
      // The landing has a sound of its own (cues.ts).
      const settled = pose.mode === "ride" && num(pose.modeTime, 0, 1e6) > 0.25;
      if (settled && bump > 0.22 && bump > lastBump + 0.05 && sinceSlap > 0.12) {
        out.slap = Math.min(1, bump) * (0.35 + 0.65 * fast);
        sinceSlap = 0;
      }
      lastBump = bump;

      // ── The jet: it steps aside for a wave, sinking to its low note as it goes ──
      const jet = num(rider.jet, 0, 1) * (1 - 0.94 * riding);
      // An ear stops hearing what does not change, and is glad to: a steady cruise hums at half of what setting off does.
      cruise = ease(cruise, jet, dt, 3.5, 1);
      out.jet = fell ? 0 : jet * (1 - 0.5 * Math.min(1, cruise / (jet + 0.02)));
      // It slides between three notes and rests on them (D, A, D), so a long cruise is never out of tune with anything.
      // No motor holds a note dead still: a few hundredths of a step either way.
      const waver = 0.09 * (drift(t, 2.6, 3.3) - 0.5);
      out.jetHz = 146.83 * Math.pow(2, (7 * smooth01(0.2, 0.32, jet) + 5 * smooth01(0.64, 0.82, jet) + waver) / 12);

      // ── Wind ──
      const gust = drift(t, 0.6, 2.2);
      const height = smooth01(4, 26, cy);
      out.wind = (0.1 + 0.55 * Math.pow(over / 26, 1.6) + 0.3 * height + 0.42 * air) * (0.72 + 0.5 * gust) * clear;
      out.windHz = 330 + 420 * smooth01(0, 26, over) + 260 * air + 170 * gust;
      out.whistle = (0.55 * smooth01(13, 27, over) + 0.45 * air * smooth01(5, 16, over)) * gust * clear;

      // ── The island ──
      const night = nightOf(f.day);
      out.landAway = places ? shore.away : 2000;
      const close = 1 - smooth01(40, 520, out.landAway);
      out.night = night;
      out.landPan = (shore.toX * east + shore.toZ * south) * 0.75;
      out.leaves = (1 - smooth01(25, 230, places ? shore.away : 2000)) * (0.12 + 0.88 * Math.pow(gust, 1.6));
      const wx0 = SHOWER.x - cx;
      const wz0 = SHOWER.z - cz;
      const wd = Math.hypot(wx0, wz0, cy - 12) + 1;
      out.falls = 1 / (1 + Math.pow(wd / 24, 1.7));
      out.fallsPan = ((wx0 * east + wz0 * south) / wd) * 0.8;
      out.insects = night * (0.12 + 0.88 * close) * (places ? 1 : 0);
      // They sing most as the sun comes up, and again as it goes.
      const day = num(f.day, 0, 1, 0.5);
      const chorus = Math.exp(-(((day - 0.29) / 0.05) ** 2)) + 0.6 * Math.exp(-(((day - 0.73) / 0.05) ** 2));
      out.birds = (1 - night) * close * (0.6 + 0.6 * chorus);
      out.frogs = night * close;
      out.echo = places ? 0.12 + 0.2 * close + 0.68 * shore.walled : 0.12;

      // ── For the music ──
      out.riding = riding > 0.5 && on;
      const good = on ? smooth01(1.5, 5, rideTime) * (0.25 + 0.5 * smooth01(7, 17, speed) + 0.3 * smooth01(2, 9, H)) : 0;
      flow = ease(flow, Math.min(1, good + (on ? spray * 0.15 : 0)), dt, 1.4, 1.2);
      out.flow = flow;
      return out;
    },

    rest(dt, out) {
      const go = 1 - Math.exp(-dt / 0.25);
      const slow = 1 - Math.exp(-dt / 1.5);
      for (const k of ["rush", "rail", "chatter", "jet", "whistle", "tube", "stay", "under", "hush", "surge"] as const) out[k] -= out[k] * go;
      wet -= wet * go;
      air -= air * go;
      down -= down * go;
      // What was roaring at your shoulder steps back to where the rest of the surf is, and the sea, which stands
      // still in the picture, goes on breathing in the dark behind it, as slowly as it would have.
      idle += dt;
      const breath = 0.5 - 0.5 * Math.cos((idle * Math.PI * 2) / 13);
      out.far += (0.09 + 0.11 * breath - out.far) * slow;
      out.farHz += (420 + 420 * breath - out.farHz) * slow;
      out.swell += (Math.min(out.swell, 0.2) - out.swell) * slow;
      out.roar += (Math.min(out.roar, 0.06) - out.roar) * slow;
      out.foam -= out.foam * slow;
      out.fizz -= out.fizz * slow;
      out.wind += (Math.min(out.wind, 0.14) - out.wind) * slow;
      roar = out.roar;
      foam = out.foam;
      fizz -= fizz * slow;
      surge = out.surge;
      out.boom = 0;
      out.slap = 0;
      out.riding = false;
      riding -= riding * go;
      flow -= flow * slow;
      out.flow = flow;
      return out;
    },
  };
}

import { readdirSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { createElement } from "react";
import { renderToString } from "react-dom/server";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { STATIONS } from "../../lib/dyning/audio/tunes";
import { BOARDS } from "../../lib/dyning/content/boards";
import { BREAKS } from "../../lib/dyning/content/breaks";
import * as copy from "../../lib/dyning/content/copy";
import { HOME_AT } from "../../lib/dyning/content/feed";
import { PLACES } from "../../lib/dyning/content/places";
import { WARDROBE } from "../../lib/dyning/content/wardrobe";
import { FABRICS, FACE, noLand, type Land, type Route, type Spot } from "../../lib/dyning/land/format";
import { atOnce } from "../../lib/dyning/land/noise";
import { createRig } from "../../lib/dyning/render/camera";
import { unpackWorld, type World } from "../../lib/dyning/sea/field";
import { createSea, setSize } from "../../lib/dyning/sea/sea";
import { makeWalkPose } from "../../lib/dyning/sim/afoot";
import type { DyningView, Frame, HudState, Medal, V3, Ware } from "../../lib/dyning/types";
import { createAfoot } from "../../lib/dyning/ui/afoot";
import { AFTER, TRIES, keep } from "../../lib/dyning/ui/again";
import { placeOf, planChart, shapeOf, toPage, type Box, type DoorSpot } from "../../lib/dyning/ui/chart-plan";
import { Door, stands, type Caller } from "../../lib/dyning/ui/door";
import { comingTo } from "../../lib/dyning/ui/forecast";
import { boardDrawing, spell } from "../../lib/dyning/ui/glyphs";
import { bellCard, doorsOf, lostCard, marksOf } from "../../lib/dyning/ui/hud";
import { MINI, dishOf, fromAfar, lightAt, onRim, rangeAt, stepped, toGlass, turnTo } from "../../lib/dyning/ui/minimap";
import { onward } from "../../lib/dyning/ui/pause";
import { Phone, PhoneLying } from "../../lib/dyning/ui/phone";
import { lens, toRim, type Eye } from "../../lib/dyning/ui/place";
import { SHEET, townSheets, type Sheet } from "../../lib/dyning/ui/town";

/**
 * What is written on the picture, on land and on the two maps: where it
 * goes, what it says, and that it is still there after a phone has taken
 * the graphics away. Arithmetic and words; how it looks is looked at.
 */

const HERE = join(__dirname, "..", "..");
const world = unpackWorld(Uint8Array.from(readFileSync(join(HERE, "public", "dyning", "world.v1.bin"))).buffer);
const apart = (a: Box, b: Box): boolean => a.x + a.w <= b.x || b.x + b.w <= a.x || a.y + a.h <= b.y || b.y + b.h <= a.y;

// ---------------------------------------------------------------- where he is on the page

describe("he, on the page", () => {
  /** His head and his feet as a share of the page's height, from the top, once the camera has settled behind him at that pace. */
  async function stands(w: number, h: number, pace: number): Promise<{ head: number; feet: number; x: number }> {
    const sea = createSea(await world);
    const rig = createRig();
    const pos: V3 = [0, 12, 0];
    const man = { pos, vel: [0, 0, pace] as V3, yaw: 0, pose: makeWalkPose() };
    rig.cut();
    for (let i = 0; i < 180; i++) {
      pos[2] += pace / 60;
      rig.update({ rider: null as never, p: pos, sea, time: 60, dt: 1 / 60, aspect: w / h, calm: false, rumble: 0, mode: "foot", man, solid: null, look: { x: 0, y: 0 } });
    }
    const eye = lens(w, h, { pos: rig.pos, forward: rig.forward, up: rig.up, fov: rig.fov, under: 0 });
    const head = eye.see([pos[0], pos[1] + 1.8, pos[2]]);
    return { head: head.y / h, feet: eye.see(pos).y / h, x: head.x / w };
  }
  const css = readFileSync(join(HERE, "app", "(house)", "games", "surferdude", "dyning.css"), "utf8");
  const over = (rule: RegExp): number => Number(rule.exec(css)?.[1]) / 100;

  it("is not written across: under two thumbs what is said on land ends over his head", async () => {
    // As it stands in the stylesheet: from the foot of the page, for one that lies down and for one that stands up.
    const flat = over(/\[data-hands="touch"\] \.dy-line:not\(\[data-there\]\) \{\s*bottom: calc\((\d+) \* var\(--dy-1vh\)\)/);
    const tall = over(/@media \(max-aspect-ratio: 1\/1\) \{\s*\[data-hands="touch"\] \.dy-line:not\(\[data-there\]\) \{\s*bottom: calc\((\d+) \* var\(--dy-1vh\)\)/);
    const lesson = over(/\.dy-hud\[data-mode="foot"\] > \.dy-hint \{\s*bottom: calc\((\d+) \* var\(--dy-1vh\)\)/);
    for (const [w, h, from] of [[390, 844, Math.min(tall, lesson)], [320, 568, Math.min(tall, lesson)], [820, 1180, Math.min(tall, lesson)], [844, 390, flat], [1180, 820, flat]] as const) {
      for (const pace of [0, 4.2, 7]) {
        const { head, feet, x } = await stands(w, h, pace);
        expect(head, `${w} by ${h} at ${pace} m/s`).toBeGreaterThan(1 - from);
        // And he is in the middle of it, with his feet over the row the thumbs' keys stand in.
        expect(feet).toBeLessThan(0.9);
        expect(Math.abs(x - 0.45)).toBeLessThan(0.08);
      }
    }
  });
});

// ---------------------------------------------------------------- where a thing is on the page

describe("a thing out there, on the page", () => {
  const camera = (yaw: number, pitch = 0): Frame["camera"] => ({ pos: [10, 5, -20], forward: [Math.sin(yaw) * Math.cos(pitch), Math.sin(pitch), -Math.cos(yaw) * Math.cos(pitch)], up: [0, 1, 0], fov: 60, under: 0 });
  /** So far ahead of him, to his right, and over him, m. */
  const from = (yaw: number, ahead: number, right: number, up: number): [number, number, number] => [10 + Math.sin(yaw) * ahead + Math.cos(yaw) * right, 5 + up, -20 - Math.cos(yaw) * ahead + Math.sin(yaw) * right];

  it("is in the middle when he looks straight at it, whichever way that is", () => {
    for (let yaw = 0; yaw < 6.2; yaw += 0.4) {
      const at = lens(1280, 720, camera(yaw)).see(from(yaw, 12, 0, 0));
      expect(at.x).toBeCloseTo(640, 6);
      expect(at.y).toBeCloseTo(360, 6);
      expect(at.far).toBeCloseTo(12, 6);
      expect(at.ahead && at.inside).toBe(true);
    }
  });

  it("is to the right when it is to his right, and higher when it is higher", () => {
    for (const yaw of [0, 1, 2.5, 4]) {
      const l = lens(1280, 720, camera(yaw));
      // Half the height of the picture is a tangent of 30 degrees away.
      expect(l.see(from(yaw, 10, 10 * Math.tan(Math.PI / 6), 0)).x).toBeCloseTo(640 + 360, 6);
      expect(l.see(from(yaw, 10, 0, 10 * Math.tan(Math.PI / 6))).y).toBeCloseTo(0, 6);
      expect(l.see(from(yaw, 10, -3, 0)).x).toBeLessThan(640);
    }
  });

  it("is not in the picture when it is behind him, and points the shorter way round", () => {
    const l = lens(1280, 720, camera(1.2));
    const box = { left: 50, right: 50, top: 60, bottom: 90 };
    for (const right of [-6, -0.5, 0.5, 6]) {
      const at = l.see(from(1.2, -8, right, 1));
      expect(at.ahead).toBe(false);
      expect(at.inside).toBe(false);
      const rim = toRim(1280, 720, box, at);
      expect(Math.sign(rim.x - 640)).toBe(Math.sign(right));
      expect(Math.sign(Math.cos(rim.turn))).toBe(Math.sign(right));
    }
  });

  it("is pointed at from the edge of the picture and never from outside it", () => {
    const box = { left: 50, right: 70, top: 60, bottom: 90 };
    for (let yaw = 0; yaw < 6.2; yaw += 0.13) {
      for (const [w, h] of [[1280, 720], [390, 844], [844, 390]]) {
        const rim = toRim(w, h, box, lens(w, h, camera(yaw, 0.2)).see([90, 14, 33]));
        expect(rim.x).toBeGreaterThanOrEqual(box.left - 1e-6);
        expect(rim.x).toBeLessThanOrEqual(w - box.right + 1e-6);
        expect(rim.y).toBeGreaterThanOrEqual(box.top - 1e-6);
        expect(rim.y).toBeLessThanOrEqual(h - box.bottom + 1e-6);
        const edge = Math.min(rim.x - box.left, w - box.right - rim.x, rim.y - box.top, h - box.bottom - rim.y);
        expect(Math.abs(edge)).toBeLessThan(1e-6);
      }
    }
  });
});

// ---------------------------------------------------------------- the small map

describe("the small map", () => {
  it("sees further the faster he goes, and less far among houses", () => {
    for (const foot of [false, true]) {
      let last = 0;
      for (let v = 0; v < 20; v += 0.5) {
        const r = rangeAt(v, foot);
        expect(r).toBeGreaterThanOrEqual(last);
        last = r;
      }
      expect(rangeAt(0, foot)).toBe(foot ? MINI.nearFoot : MINI.near);
      expect(last).toBe(foot ? MINI.farFoot : MINI.far);
    }
    expect(MINI.farFoot).toBeLessThan(MINI.near);
  });

  it("has what is ahead of him over him, and what is to his right to the right", () => {
    const d = dishOf(168);
    for (let turn = -3; turn < 3; turn += 0.5) {
      // The way he looks: 0 north, clockwise.
      const [ax, ay] = toGlass(d, 0.3, turn, Math.sin(turn) * 100, -Math.cos(turn) * 100);
      expect(ax).toBeCloseTo(0, 6);
      expect(ay).toBeCloseTo(d.mid - 30, 6);
      const [rx, ry] = toGlass(d, 0.3, turn, Math.cos(turn) * 100, Math.sin(turn) * 100);
      expect(rx).toBeCloseTo(30, 6);
      expect(ry).toBeCloseTo(d.mid, 6);
    }
  });

  it("puts what is too far away on its rim, the same way it is", () => {
    for (const size of [112, 168, 210]) {
      const d = dishOf(size);
      for (let a = 0; a < 6.2; a += 0.3) {
        const x = Math.cos(a) * 900;
        const y = d.mid + Math.sin(a) * 900;
        const [rx, ry] = onRim(d, d.map, x, y);
        expect(Math.hypot(rx, ry)).toBeCloseTo(d.map, 6);
        expect(Math.atan2(ry - d.mid, rx)).toBeCloseTo(Math.atan2(y - d.mid, x), 6);
      }
    }
  });

  it("has the way home in its ring from however far off, from the sea as well, where one sign is enough for the town", () => {
    const signs = ["home", "shop", "flag", "bell", "board"] as const;
    expect(signs.filter((k) => fromAfar(k, true))).toEqual(["home", "shop", "board"]);
    expect(signs.filter((k) => fromAfar(k, false))).toEqual(["home", "board"]);
  });

  it("turns the shorter way, and in steps that do not tremble", () => {
    expect(turnTo(3, -3)).toBeCloseTo(Math.PI * 2 - 6);
    expect(turnTo(0.1, 0.4)).toBeCloseTo(0.3);
    const one = (Math.PI * 2) / MINI.steps;
    // Right between two of them it stays where it is, whichever that is.
    expect(stepped(0, one * 0.5)).toBe(0);
    expect(stepped(one, one * 0.5)).toBe(one);
    expect(stepped(0, one * 0.9)).toBeCloseTo(one);
  });

  it("is dim by night and never dark", () => {
    for (let day = 0; day < 1; day += 0.01) {
      expect(lightAt(day)).toBeGreaterThan(0.5);
      expect(lightAt(day)).toBeLessThanOrEqual(1);
    }
    expect(lightAt(0.5)).toBe(1);
    expect(lightAt(0)).toBeLessThan(0.6);
  });
});

// ---------------------------------------------------------------- the town, from above

describe("the town from above", () => {
  /** Flat ground at 3 m, everywhere. */
  const flat = { size: 4000, height: { n: 2, data: new Float32Array([3, 3, 3, 3]) } } as unknown as World;
  const tile = FABRICS.indexOf("tile");
  const stone = FABRICS.indexOf("stone");
  type P3 = [number, number, number];
  /** Four corners seen from above, against the clock as they are seen from there, as two faces. */
  const quad = (a: P3, b: P3, c: P3, d: P3): number[] => [...a, ...b, ...c, ...a, ...c, ...d];
  /** A house of 8 by 12 m with its ridge from north to south, and the paving round it. */
  const house = (x: number, z: number): { corners: number[]; fabric: number[] } => ({
    corners: [
      ...quad([x, 6, z], [x, 6, z + 12], [x + 4, 9, z + 12], [x + 4, 9, z]),
      ...quad([x + 4, 9, z], [x + 4, 9, z + 12], [x + 8, 6, z + 12], [x + 8, 6, z]),
      ...quad([x - 10, 3.1, z - 10], [x - 10, 3.1, z + 22], [x + 18, 3.1, z + 22], [x + 18, 3.1, z - 10]),
      // A wall, and the underside of a floor: neither is on a plan.
      ...quad([x, 3, z], [x, 6, z], [x, 6, z + 12], [x, 3, z + 12]),
      ...quad([x, 5, z], [x + 8, 5, z], [x + 8, 5, z + 12], [x, 5, z + 12]),
    ],
    fabric: [tile, tile, tile, tile, stone, stone, tile, tile, tile, tile],
  });
  const landOf = (...all: ReturnType<typeof house>[]): Land => ({ ...noLand(), corners: new Float32Array(all.flatMap((h) => h.corners)), fabric: new Uint8Array(all.flatMap((h) => h.fabric)) });
  const N = SHEET.side / SHEET.point;
  const M = N + 2;
  const look = (sheets: Sheet[], x: number, z: number): number[] => {
    const ix = Math.floor(x / SHEET.point);
    const iz = Math.floor(z / SHEET.point);
    const s = sheets.find((q) => q.i === Math.floor(ix / N) && q.j === Math.floor(iz / N));
    if (!s) return [0, 0, 0, 0];
    const o = ((iz - s.j * N + 1) * M + ix - s.i * N + 1) * 4;
    return [...s.data.slice(o, o + 4)];
  };
  const bright = (c: number[]): number => c[0] + c[1] + c[2];

  it("has a roof with two sides, the stones round it, and its shadow away from the light", () => {
    const sheets = atOnce(townSheets(landOf(house(20, 20)), flat));
    const west = look(sheets, 22, 26);
    const east = look(sheets, 26, 26);
    const stones = look(sheets, 16, 16);
    expect(west[3]).toBe(255);
    expect(east[3]).toBe(255);
    // Baked clay on both, and the light comes from the west.
    for (const c of [west, east]) expect(c[0]).toBeGreaterThan(c[2] * 1.8);
    expect(bright(west)).toBeGreaterThan(bright(east) * 1.12);
    expect(stones[3]).toBeGreaterThan(150);
    expect(Math.max(...stones.slice(0, 3)) - Math.min(...stones.slice(0, 3))).toBeLessThan(60);
    // Beside it in the south and east it is darker than in the open, and in the north and west it is not.
    expect(bright(look(sheets, 28.6, 27))).toBeLessThan(bright(stones) * 0.9);
    expect(bright(look(sheets, 19.2, 25))).toBeGreaterThan(bright(stones) * 0.95);
    // And nothing where nothing is.
    expect(look(sheets, 55, 55)[3]).toBe(0);
  });

  it("is only as large as what has been built", () => {
    const sheets = atOnce(townSheets(landOf(house(20, 20), house(-330, 410)), flat));
    expect(sheets.length).toBeLessThanOrEqual(5);
    expect(atOnce(townSheets(noLand(), flat))).toEqual([]);
  });

  it("has no seam between two sheets", () => {
    // Right across the corner of four of them.
    const sheets = atOnce(townSheets(landOf(house(-4, -6)), flat));
    expect(sheets).toHaveLength(4);
    const at = (i: number, j: number): Sheet => sheets.find((s) => s.i === i && s.j === j)!;
    const point = (s: Sheet, x: number, z: number): number[] => [...s.data.slice(((z + 1) * M + x + 1) * 4, ((z + 1) * M + x + 1) * 4 + 4)];
    for (let k = 0; k < N; k++) {
      expect(point(at(-1, -1), N, k)).toEqual(point(at(0, -1), 0, k));
      expect(point(at(0, -1), -1, k)).toEqual(point(at(-1, -1), N - 1, k));
      expect(point(at(-1, -1), k, N)).toEqual(point(at(-1, 0), k, 0));
    }
  });

  it("leaves out what one walks through, and the leaves", () => {
    const h = house(20, 20);
    const air = { corners: h.corners, fabric: h.fabric.map((f) => f | FACE.through) };
    expect(atOnce(townSheets(landOf(air), flat))).toEqual([]);
    expect(atOnce(townSheets(landOf({ corners: h.corners, fabric: h.fabric.map(() => FABRICS.indexOf("leaf")) }), flat))).toEqual([]);
  });
});

// ---------------------------------------------------------------- the chart, for whoever hears it

describe("the chart, read aloud", () => {
  const town = { name: "Saltvik", x: 0, z: 0, r: 100 };
  const square = { name: "Torget", x: 20, z: 0, r: 15 };
  const light = { name: "Fyren", x: -500, z: 0, r: 40 };

  it("says the street and not the wave when he is on land", () => {
    // In two at once: the smaller one says more. The order they come in does not matter.
    for (const all of [[town, square, light], [light, square, town]]) {
      expect(placeOf(all, 22, 3)).toEqual({ place: square, far: false });
      expect(placeOf(all, -40, 3)).toEqual({ place: town, far: false });
      expect(placeOf(all, -400, 0)).toEqual({ place: light, far: true });
      expect(placeOf(all, -150, 0)).toEqual({ place: town, far: true });
    }
    expect(placeOf([], 0, 0)).toBeNull();
    expect(copy.chartLabel("Torget", false, 0, 3, 24, [], true)).toContain("You are at Torget, facing");
    expect(copy.chartLabel("Fyren", true, 0, 3, 24, [], true)).toContain("You are not far from Fyren, facing");
    expect(copy.chartLabel("Plask", true, 0, 3, 24, [])).toContain("You are somewhere off Plask, facing");
  });
});

// ---------------------------------------------------------------- the two doors

const spot = (k: Spot["k"], x: number, z: number, note = ""): Spot => ({ id: `${k}${x}${z}`, k, p: [x, 5, z], yaw: 0, note });
const route = (id: string, x: number, z: number): Route => ({ id, name: id, about: "", start: [x, 5, z, 0], gates: [], coins: [], end: [0, 0, 0], grade: 1 }) as unknown as Route;
const island = { spots: [spot("board", 15, -80, "sillen"), spot("board", 25, -90, "bordet"), spot("talk", 3, 4)], routes: [route("taken", 9, -85), route("fyren", -500, 200)] } as unknown as Land;

describe("the doors on land", () => {
  it("are his own and the one among the boards", () => {
    expect(doorsOf(island)).toEqual([
      { id: "shop", x: 20, z: -85 },
      { id: "home", x: HOME_AT[0], z: HOME_AT[1] },
    ]);
    expect(marksOf(island).map((m) => m.kind)).toEqual(["shop", "home", "flag", "flag"]);
  });

  it("are not promised before there is a shop", () => {
    expect(doorsOf({ spots: [], routes: [] } as unknown as Land).map((d) => d.id)).toEqual(["home"]);
  });

  const doors: DoorSpot[] = doorsOf(island);
  const all = PLACES.map((p) => p.id);
  for (const [w, h, list, wall] of [
    [1240, 640, 300, 250],
    [1280, 720, 330, 300],
    [1440, 900, 360, 330],
    [1920, 1080, 420, 420],
    [2560, 1440, 460, 520],
  ] as const)
    it(`stand on the chart at ${w} by ${h} with their names to be read and pressed`, async () => {
      const keepOut: Box[] = [
        { x: 0, y: 0, w: list, h },
        { x: w - wall, y: 60, w: wall, h: 420 },
      ];
      const plan = planChart({ w, h, keep: keepOut, list, wall, world: await world, seen: all, doors });
      expect(shapeOf(w, h)).toBe("wide");
      expect(plan.doors.map((d) => d.id).sort()).toEqual(["home", "shop"]);
      for (const d of plan.doors) {
        const spotOf = doors.find((s) => s.id === d.id)!;
        expect(d.at).toEqual(toPage(plan.view, w, h, spotOf.x, spotOf.z));
        expect(d.text).toBe(copy.MAP.doors[d.id].name);
        expect(d.box.w).toBeGreaterThanOrEqual(44);
        expect(d.box.h).toBeGreaterThanOrEqual(44);
        // The word itself: nobody else's name on it, not under the column, not under the picture, not on the other door.
        const word: Box = { x: d.x - (d.text.length * 8.3) / 2, y: d.y - 14, w: d.text.length * 8.3, h: 18 };
        for (const b of plan.breaks) expect(apart(word, b.box), `${d.id} on ${b.id}`).toBe(true);
        for (const b of keepOut) expect(apart(word, b), `${d.id} under the page's own words`).toBe(true);
        for (const p of plan.places) if (p.text) expect(apart(word, { x: p.anchor === "start" ? p.x : p.anchor === "end" ? p.x - p.text.length * 7 : p.x - p.text.length * 3.5, y: p.y - 12, w: p.text.length * 7, h: 14 }), `${d.id} on ${p.text}`).toBe(true);
        expect(Math.hypot(d.x - d.at[0], d.y - d.at[1])).toBeLessThan(190);
        expect(d.line).toMatch(/^M-?[\d.]+ -?[\d.]+L-?[\d.]+ -?[\d.]+$/);
      }
      const [a, b] = plan.doors;
      expect(Math.abs(a.y - b.y) > 16 || Math.abs(a.x - b.x) > (a.text.length + b.text.length) * 4.2, "one door's name on the other's").toBe(true);
    });

  it("are marks alone on a small chart", async () => {
    for (const [w, h] of [[390, 844], [844, 390], [320, 568], [768, 1024]]) {
      const plan = planChart({ w, h, keep: [], list: w > h ? 360 : h * 0.5, world: await world, seen: all, doors });
      expect(plan.doors).toHaveLength(2);
    }
  });
});

// ---------------------------------------------------------------- what is said

const wareOf = (o: Partial<Ware>): Ware => ({ kind: "board", id: "sillen", price: 1900, owned: false, using: false, can: true, ...o }) as Ware;
/** Every key that sim/roam.ts and sim/life hand over, and what they are about. */
const ASKED = [
  ["buy", "Sillen"],
  ["ride", "Sillen"],
  ["wear", "Keps"],
  ["pick", "Gamla"],
  ["mount", "Gamla"],
  ["off", "up"],
  ["off", "sand"],
  ["sleep", ""],
  ["ring", ""],
  ["talk", "Glass-Göran"],
  ["talk", ""],
  ["photo", ""],
  ["radio", ""],
  ["read", ""],
  ["knock", ""],
  ["borrow", "the keeper's moped"],
  ["lift", ""],
  ["do", "Give her the wax"],
  ["do", "Take the captain's cap"],
] as const;
const quiet = (s: string): void => {
  expect(s, s).not.toMatch(/[!–—]| - |undefined|NaN|\bnull\b/);
  expect(s, s).not.toMatch(/\b[A-ZÅÄÖ]{4,}\b/);
};

describe("what the key does", () => {
  it("is said for everything that is asked, in few words", () => {
    for (const [key, name] of ASKED) {
      for (const day of [0.1, 0.5, 0.9]) {
        const { line, short } = copy.promptWords({ key, name }, key === "buy" || key === "wear" ? wareOf({}) : null, day);
        expect(line, key).not.toBe("Do it");
        expect(line.length, line).toBeLessThanOrEqual(34);
        // The thumb's own key: what is longer than this makes it a plank.
        expect(short.length, short).toBeLessThanOrEqual(20);
        quiet(line);
        quiet(short);
      }
    }
  });

  it("covers what the rules can ask", () => {
    const src = readFileSync(join(HERE, "lib", "dyning", "sim", "life", "here.ts"), "utf8");
    const keys = [.../type PromptKey =([^;]+);/.exec(src)![1].matchAll(/"(\w+)"/g)].map((m) => m[1]);
    expect(keys.length).toBeGreaterThan(8);
    for (const key of [...keys, "off"]) expect(copy.promptWords({ key, name: "x" }, null).line, key).not.toBe("Do it");
  });

  it("knows the evening from the morning, and on from off", () => {
    expect(copy.promptWords({ key: "off", name: "seat" }, null)).toEqual({ line: "Get off", short: "Get off" });
    expect(copy.promptWords({ key: "sleep", name: "" }, null, 0.5).line).toBe("Sleep till evening");
    expect(copy.promptWords({ key: "sleep", name: "" }, null, 0.8).line).toBe("Sleep till morning");
    expect(copy.promptWords({ key: "sleep", name: "" }, null, 0.1).line).toBe("Sleep till morning");
    expect(copy.promptWords({ key: "wear", name: "Keps" }, wareOf({ kind: "wear", using: true }))).not.toEqual(copy.promptWords({ key: "wear", name: "Keps" }, wareOf({ kind: "wear" })));
    expect(copy.promptWords({ key: "buy", name: "Sillen" }, wareOf({})).line).toBe("Buy Sillen, 1,900 kr");
  });

  it("does not say buy to somebody who cannot pay for it: he can ask, and Barbro says what is missing", () => {
    for (const kind of ["board", "wear"] as const) {
      const dear = copy.promptWords({ key: "buy", name: "Sillen" }, wareOf({ kind, can: false }));
      expect(dear).toEqual({ line: "Ask about Sillen", short: "Ask" });
      expect(copy.promptWords({ key: "buy", name: "Sillen" }, wareOf({ kind })).line).toMatch(/^Buy Sillen/);
    }
  });

  it("has an errand's own words for what is done there, and its first word where there is no room", () => {
    expect(copy.promptWords({ key: "do", name: "Give her the wax" }, null)).toEqual({ line: "Give her the wax", short: "Give her the wax" });
    expect(copy.promptWords({ key: "do", name: "Take the captain's cap" }, null).short).toBe("Take");
    const src = readFileSync(join(HERE, "lib", "dyning", "content", "errands.ts"), "utf8");
    const said = [...src.matchAll(/\b(?:give|leave|take|lift): "([^"]+)"/g)].map((m) => m[1]);
    expect(said.length).toBeGreaterThan(8);
    for (const name of said) {
      const { line, short } = copy.promptWords({ key: "do", name }, null);
      expect(line.length, line).toBeLessThanOrEqual(34);
      expect(short.length, short).toBeLessThanOrEqual(20);
      quiet(line);
    }
  });

  it("is drawn with a key in it for each pair of hands", () => {
    for (const key of ["E", "X", "act"]) expect(spell(`[${key}] Climb on`, key === "X")).toMatch(/<(kbd|svg)/);
  });
});

describe("the lessons on land", () => {
  it("are there for everything that the teacher teaches", () => {
    const src = readFileSync(join(HERE, "lib", "dyning", "sim", "life", "teach.ts"), "utf8");
    const keys = [.../export type LandHint = ([^;]+);/.exec(src)![1].matchAll(/"(\w+)"/g)].map((m) => m[1]);
    expect(keys.length).toBeGreaterThanOrEqual(12);
    for (const key of keys) {
      const hint = copy.HINTS[key as copy.HintKey];
      expect(hint, key).toBeDefined();
      for (const hands of ["keys", "touch", "pad"] as const) quiet(hint[hands]);
    }
  });

  it("change thumbs for whoever wants them changed", () => {
    expect(copy.mirrored("Left thumb: walk. The right thumb looks.")).toBe("Right thumb: walk. The left thumb looks.");
    expect(copy.mirrored("Turn left at the pier")).toBe("Turn left at the pier");
    for (const row of copy.LEGEND.touch.rows) expect(copy.mirrored(copy.mirrored(row.does))).toBe(row.does);
  });
});

describe("figures", () => {
  it("are written as on a price tag, on a watch, and as somebody says them", () => {
    expect([0, 5, 190, 1900, 12500, 1234567].map(copy.kronor)).toEqual(["0", "5", "190", "1,900", "12,500", "1,234,567"]);
    expect([0, 9.99, 48.2, 60, 72.44, 600].map(copy.clockText)).toEqual(["0.0", "9.9", "48.2", "1:00.0", "1:12.4", "10:00.0"]);
    // It never shows a time he has not run yet, and never goes back.
    let last = "";
    for (let t = 0; t < 130; t += 0.05) {
      const now = copy.clockText(t);
      expect(now.length > last.length || now >= last || now.startsWith("1:") || now.startsWith("2:")).toBe(true);
      last = now;
    }
    expect([0.4, 12.4, 89, 91, 400].map(copy.inTime)).toEqual(["now", "in 12 s", "in 89 s", "in 2 min", "in 7 min"]);
  });

  it("go with words at every stoke", () => {
    expect(copy.STOKE_WORDS).toHaveLength(6);
    for (let i = 0; i <= 5; i++) {
      quiet(copy.STOKE_WORDS[i].says);
      quiet(copy.STOKE_LABEL(i));
    }
  });

  it("make a sentence at the bell, whatever the medal", () => {
    for (const m of ["gold", "silver", "bronze", null] as const)
      for (const first of [true, false]) {
        quiet(copy.routeLine("Taken", m, first));
        quiet(copy.ROUTE.spoken("Taken", 48.23, m, !first));
      }
  });
});

describe("a route once more, on the page", () => {
  const route: Route = { id: "taken", name: "Taken", about: "Over the roofs.", grade: 4, start: [0, 0, 0, 0], gates: [[0, 0, 60, 2]], coins: [], line: [{ p: [0, 0, 0] }, { p: [0, 0, 60] }] };
  const all = ["keys", "touch", "pad"] as const;

  it("has its key on the card at the bell, whatever it was worth, and on the note when the clock has stopped", () => {
    for (const hands of all) {
      const key = spell(copy.ROUTE.again[hands], hands === "pad");
      expect(key, hands).toMatch(/<(kbd|svg)[^]* once more$/);
      const cards = [lostCard(hands)];
      for (const medal of ["gold", "silver", "bronze", null] as readonly (Medal | null)[]) {
        for (const first of [true, false]) cards.push(bellCard({ k: "route", id: "taken", did: "end", seconds: 48.23, medal, best: true, gate: 1 }, route, first, hands));
      }
      for (const c of cards) {
        expect(c.html.split(key), hands).toHaveLength(2);
        expect(c.spoken.endsWith(` ${copy.ROUTE.againSpoken[hands]}`), c.spoken).toBe(true);
        quiet(c.spoken);
      }
      // Long enough to be read to the end, and the key is what stands there.
      expect(lostCard(hands).stay).toBeGreaterThanOrEqual(4.5);
      expect(lostCard(hands).html).toContain(copy.ROUTE.lost);
    }
    // The clock stops as well when he gets up on his board, and there the key is the way to the line-up.
    expect(lostCard(null).html).toContain(copy.ROUTE.lost);
    expect(lostCard(null).html).not.toContain("once more");
    expect(lostCard(null).spoken).toBe(copy.ROUTE.lost);
  });

  /** As much of a page as the words on land ask for: every part of it is there as soon as somebody asks for it. */
  class Part extends EventTarget {
    dataset: Record<string, string> = {};
    style: Record<string, string> = {};
    className = "";
    innerHTML = "";
    textContent = "";
    offsetWidth = 10;
    offsetHeight = 10;
    children: Part[] = [];
    named = new Map<string, string>();
    private readonly parts = new Map<string, Part>();
    append(e: Part): void {
      this.children.push(e);
    }
    querySelector(q: string): Part {
      if (!this.parts.has(q)) {
        const p = new Part();
        if (q === ".dy-flow") for (let i = 0; i < 4; i++) p.append(new Part());
        this.parts.set(q, p);
      }
      return this.parts.get(q)!;
    }
    querySelectorAll(): Part[] {
      return [];
    }
    setAttribute(name: string, value: string): void {
      this.named.set(name, value);
    }
    toggleAttribute(): void {}
    remove(): void {}
  }
  afterEach(() => vi.unstubAllGlobals());

  it("has a key of its own on the glass for as long as it would do something, with the route's name on it", () => {
    vi.stubGlobal("document", { createElement: () => new Part() });
    const home = new Part();
    let pressed = 0;
    const afoot = createAfoot(home as unknown as HTMLElement, { calm: () => false, hands: () => "touch", act: () => {}, tell: () => {}, again: () => void pressed++ });
    const eye = { w: 390, h: 844, px: 700, see: () => ({ x: 0, y: 0, far: 9, ahead: true, inside: true }), rim: () => ({ x: 0, y: 0, turn: 0 }) } as unknown as Eye;
    const frame = { dt: 1 / 60, day: 0.5, events: [], man: { pos: [0, 0, 0], yaw: 0, pose: makeWalkPose() } } as unknown as Frame;
    const show = (again: string | null): void => afoot.frame({ mode: "foot", prompt: null, ware: null, route: null, again, flow: 0, money: 0 } as unknown as HudState, frame, eye, false, null);
    const page = home.children[0];
    expect(page.innerHTML).toMatch(/<button type="button" class="dy-again"><svg/);
    const key = page.querySelector(".dy-again");
    show(null);
    expect(key.dataset.at).toBeUndefined();
    show("Taken");
    expect(key.dataset.at).toBe("in");
    expect(key.named.get("aria-label")).toBe(copy.ROUTE.againKey("Taken"));
    quiet(copy.ROUTE.againKey("Taken"));
    // While the other thumb is on its stick a phone sends no click: the finger that comes down is the press. A mouse, and whoever hears the page, sends one.
    const send = (type: string, pointerType?: string): void => void key.dispatchEvent(Object.assign(new Event(type), { pointerType }));
    send("pointerdown", "touch");
    expect(pressed).toBe(1);
    send("pointerdown", "mouse");
    expect(pressed).toBe(1);
    send("click");
    expect(pressed).toBe(2);
    show("Trapporna");
    expect(key.named.get("aria-label")).toBe(copy.ROUTE.againKey("Trapporna"));
    show(null);
    expect(key.dataset.at).toBe("out");
    // And when all of it is taken down, it listens to nobody any more.
    afoot.destroy();
    send("pointerdown", "touch");
    send("click");
    expect(pressed).toBe(2);
  });

  it("is large enough for a finger, and is not there for whoever has keys", () => {
    const css = readFileSync(join(HERE, "app", "(house)", "games", "surferdude", "dyning.css"), "utf8");
    const own = /\n\.dy-again \{([^}]*)\}/.exec(css)![1];
    for (const side of ["width", "height"]) expect(Number(new RegExp(`\\b${side}: (\\d+)px`).exec(own)![1]), side).toBeGreaterThanOrEqual(44);
    // Not only out of sight: out of the way of a finger, of the Tab key and of a screen reader.
    expect(own).toMatch(/visibility: hidden/);
    expect(own).toMatch(/display: none/);
    const shown = [...css.matchAll(/\n([^\n{}]*\.dy-again[^\n{}]*) \{[^}]*display: (?!none)/g)].map((m) => m[1]);
    expect(shown).toEqual(['[data-hands="touch"] .dy-again']);
  });
});

describe("what the page is made of", () => {
  const dir = join(HERE, "lib", "dyning", "ui");
  const parts = readdirSync(dir).filter((f) => f.endsWith(".tsx"));

  it("has no fieldset in it: Safari puts a legend on a line of its own", () => {
    expect(parts.length).toBeGreaterThan(5);
    for (const f of parts) expect(readFileSync(join(dir, f), "utf8"), f).not.toMatch(/<(fieldset|legend)\b/);
  });

  it("has a way home in it as it is sent, for whoever cannot run it", () => {
    const nothing = (): void => {};
    const sent = renderToString(createElement(Door, { state: "loading", loaded: 0, why: "broken", calm: false, onOpen: nothing, onAshore: nothing, onGone: nothing }));
    expect(sent).toContain(copy.FAILED.asleep);
    expect(sent).toMatch(new RegExp(`<a [^>]*href="${copy.HOUSE}"`));
    expect(sent).toMatch(/<noscript><style>/);
  });

  it("has two ways in at the door, and neither of them is less of a door", () => {
    const nothing = (): void => {};
    const door = (state: "loading" | "ready" | "walking"): string => renderToString(createElement(Door, { state, loaded: 1, why: "broken", calm: false, onOpen: nothing, onAshore: nothing, onGone: nothing }));
    const ways = [...door("ready").matchAll(/<button type="button" class="([^"]*)" data-way="(\w+)">.*?<\/i>([^<]*)<\/button>/g)].map((m) => m.slice(1));
    expect(ways).toEqual([
      ["dy-door-way", "sea", copy.WAYS.sea],
      ["dy-door-way", "town", copy.WAYS.town],
    ]);
    // What the server sends has no key in it yet that nobody hears.
    expect(door("loading")).not.toContain("data-way");
    // And while he waits for his street it says so.
    expect(door("walking")).toContain(copy.SWEEPING);
  });

  it("opens the door by itself to whoever has stood before it for a while, and that is not who has just come back to the tab", () => {
    const who: Caller = { stirred: 0, looked: 0 };
    let now = 400_000;
    /** It is looked after him for so many seconds: how long he has stood there then. */
    const watch = (seconds: number): number => {
      let still = 0;
      for (let i = 0; i < seconds * 4; i++) still = stands(who, (now += 250));
      return still / 1000;
    };
    // It begins when he can see it, however long the page has been there.
    expect(watch(12)).toBeCloseTo(12, 0);
    // In another tab, or with the lid shut: nobody looks, and he does not wait.
    now += 60_000;
    expect(watch(1)).toBeLessThan(1.1);
    expect(watch(18)).toBeCloseTo(19, 0);
    // A short look at another one counts as well: the page knows that it was hidden.
    now += 1200;
    who.looked = 0;
    expect(watch(1)).toBeLessThan(1.1);
    // He has moved the mouse.
    who.stirred = now;
    expect(watch(5)).toBeCloseTo(5, 0);
    // A page that hangs for a moment has not been away.
    now += 1500;
    expect(watch(1)).toBeGreaterThan(7);
  });

  it("leads back to where he was, and that is not always the water", () => {
    expect(onward({ mode: "surf" } as DyningView)).toBe(copy.PAUSE.back);
    expect(onward({ mode: "foot" } as DyningView)).toBe(copy.PAUSE.on);
    expect(copy.PAUSE.on).not.toMatch(/water/i);
  });

  it("says on the phone how many bells are left", () => {
    for (const [n, words] of [[13, /^13 more posts /], [1, /^1 more post /], [0, /^Every bell/]] as const) {
      expect(copy.PHONE.moreRoutes(n)).toMatch(words);
      quiet(copy.PHONE.moreRoutes(n));
    }
  });

  it("has what he was asked for on the phone before everything else, and what is on the air", () => {
    const nothing = (): void => {};
    const view = { feed: [], music: true, life: { money: 1240 } } as unknown as DyningView;
    const errand = { line: "Buns to the treetops", more: "31 of 40 left", at: null, dye: "#e08a5c", hurry: null, who: "Bagar-Lena", told: "Forty buns." };
    const heard = () => ({ station: "kvall", name: "Kvällsvågen", tune: "Wet feet" }) as const;
    const phone = (on: "kvall" | null): string =>
      renderToString(createElement(Phone, { view, errand, radio: { on, tune: nothing, onAir: heard }, day: 0.5, stoke: 2, coming: null, land: null, leaving: false, onClose: nothing, onBack: nothing, onWear: nothing, onRide: nothing }));
    const held = phone("kvall");
    expect(held).toContain("Buns to the treetops");
    expect(held.indexOf("Buns to the treetops")).toBeLessThan(held.indexOf("Kvällsvågen"));
    expect(held).toContain(copy.PHONE.onAir("Wet feet"));
    // It is the set in the bar that one hears, and not this one.
    expect(phone(null)).not.toContain("Wet feet");
    // As it lies there, it is the first thing one sees of it as well.
    expect(renderToString(createElement(PhoneLying, { view, errand, day: 0.5, wide: true, onOpen: nothing }))).toContain("Buns to the treetops");
    expect(renderToString(createElement(PhoneLying, { view, errand: null, day: 0.5, wide: true, onOpen: nothing }))).toContain(copy.PHONE.quiet);
  });

  it("knows the stations by the names they go by on the air", () => {
    expect(Object.keys(copy.PHONE.stations)).toEqual(STATIONS.map((s) => s.id));
    for (const s of STATIONS) expect(s.name).toContain(copy.PHONE.stations[s.id]);
    expect(copy.PHONE.onAir("Wet feet")).toContain("Wet feet");
    expect(copy.PHONE.onAir(null)).not.toMatch(/null/);
  });

  it("saves a picture under the name of the game", () => {
    expect(copy.PICTURE.file("strupen", 8.9)).toBe("surferdude-strupen-8.90.jpg");
  });
});

describe("what can be bought", () => {
  it("has a drawing for every board, a name and a line for everything that hangs there", () => {
    for (const b of BOARDS) {
      expect(boardDrawing(b.id)).toMatch(/^<svg/);
      expect(b.line.length, b.id).toBeGreaterThan(10);
      expect(copy.TAG.spoken(b.name, b.line, wareOf({ id: b.id, price: b.price }), 660)).toContain("660 short");
    }
    for (const i of WARDROBE) expect(copy.wornName(i.id), i.id).toBe(i.name);
    expect(copy.wornName(null)).toBe(copy.PHONE.bare);
  });
});

// ---------------------------------------------------------------- the forecast

describe("what is coming", () => {
  it("is the train that the sea is made of", async () => {
    const w = await world;
    for (const time of [0, 812.3, 5000.7]) {
      const all = comingTo(w, time);
      expect(all.map((c) => c.id)).toEqual(BREAKS.map((b) => b.id));
      for (const c of all) {
        expect(c.waves[0].seconds).toBeGreaterThanOrEqual(0);
        expect(c.waves[0].seconds).toBeLessThanOrEqual(w.period);
        for (let i = 1; i < c.waves.length; i++) expect(c.waves[i].seconds - c.waves[i - 1].seconds).toBeCloseTo(w.period, 4);
        // The big one is as big as any of them, and not further off than two sets.
        expect(c.big.height).toBeGreaterThan(Math.max(...c.waves.map((v) => v.height)) * 0.97);
        expect(c.big.seconds).toBeLessThan(w.period * 14);
      }
      const tall = new Map(all.map((c) => [c.id, c.big.height]));
      expect(tall.get("plask")).toBeLessThan(3);
      expect(tall.get("mormor")).toBeGreaterThan(9);
    }
  });

  it("is told as the game tells it, with the train to match", async () => {
    const w = await world;
    const [plain] = comingTo(w, 812.3);
    const told = [{ break: plain.id, seconds: plain.big.seconds + 3.2, height: plain.big.height * 1.05 }];
    const [said] = comingTo(w, 812.3, told);
    expect(said.big).toEqual({ seconds: told[0].seconds, height: told[0].height });
    // One of its lines stands where the words say that the big one is.
    expect(Math.min(...said.waves.map((v) => Math.abs((((v.seconds - said.big.seconds) % w.period) + w.period) % w.period)).map((v) => Math.min(v, w.period - v)))).toBeLessThan(1e-6);
    // And one that the game cannot say yet is left as it was.
    expect(comingTo(w, 812.3, [{ break: plain.id, seconds: Infinity, height: 0 }])[0]).toEqual(plain);
  });

  it("knows which of the train are the big ones", () => {
    const big = Array.from({ length: 70 }, (_, k) => setSize(k)).filter((v) => v >= 0.985).length;
    expect(big).toBeGreaterThanOrEqual(10);
    expect(big).toBeLessThan(35);
  });
});

// ---------------------------------------------------------------- a picture that is taken away

class Canvas extends EventTarget {
  replaced: Canvas | null = null;
  cloneNode(): Canvas {
    return new Canvas();
  }
  replaceWith(e: Canvas): void {
    this.replaced = e;
  }
}
const lose = (c: unknown): boolean => {
  const e = new Event("webglcontextlost", { cancelable: true });
  (c as Canvas).dispatchEvent(e);
  return e.defaultPrevented;
};

describe("a picture that is taken away", () => {
  const page = Object.assign(new EventTarget(), { hidden: false });
  beforeEach(() => {
    vi.useFakeTimers();
    page.hidden = false;
    vi.stubGlobal("document", page);
    vi.stubGlobal("window", globalThis);
  });
  afterEach(() => {
    vi.useRealTimers();
    vi.unstubAllGlobals();
  });
  const setUp = () => {
    const made: { on: unknown; gone: boolean; destroy(): void }[] = [];
    const told: boolean[] = [];
    const kept = keep(
      new Canvas() as unknown as HTMLCanvasElement,
      (on) => {
        const one = {
          on,
          gone: false,
          destroy() {
            one.gone = true;
          },
        };
        made.push(one);
        return one;
      },
      (is) => told.push(is !== null),
    );
    return { made, told, kept };
  };

  it("is made again on a canvas of its own, in the same place", () => {
    const { made, told, kept } = setUp();
    const first = kept.canvas;
    expect(kept.is).toBe(made[0]);
    // Whoever does not say that he wants it back does not get it back.
    expect(lose(first)).toBe(true);
    expect(kept.is).toBeNull();
    vi.advanceTimersByTime(AFTER + 1);
    expect(made).toHaveLength(2);
    expect(kept.is).toBe(made[1]);
    expect(kept.canvas).not.toBe(first);
    expect((first as unknown as Canvas).replaced).toBe(kept.canvas);
    expect(told).toEqual([false, true]);
  });

  it("waits until somebody looks", () => {
    const { made, kept } = setUp();
    page.hidden = true;
    lose(kept.canvas);
    vi.advanceTimersByTime(AFTER * 5);
    expect(made).toHaveLength(1);
    page.hidden = false;
    page.dispatchEvent(new Event("visibilitychange"));
    vi.advanceTimersByTime(AFTER + 1);
    expect(made).toHaveLength(2);
  });

  it("gives up when the machine means it", () => {
    const { made, kept } = setUp();
    for (let i = 0; i < TRIES + 5; i++) {
      lose(kept.canvas);
      vi.advanceTimersByTime(AFTER + 1);
    }
    expect(made).toHaveLength(1 + TRIES);
    expect(kept.is).toBeNull();
  });

  it("is gone for good when it is put away", () => {
    const { made, kept } = setUp();
    lose(kept.canvas);
    kept.destroy();
    vi.advanceTimersByTime(AFTER * 3);
    page.dispatchEvent(new Event("visibilitychange"));
    vi.advanceTimersByTime(AFTER * 3);
    expect(made).toHaveLength(1);
    const other = setUp();
    other.kept.destroy();
    expect(other.made[0].gone).toBe(true);
    lose(other.kept.canvas);
    expect(other.told).toEqual([]);
  });

  it("does without when the card has nothing to say", () => {
    let n = 0;
    const kept = keep(
      new Canvas() as unknown as HTMLCanvasElement,
      () => {
        n++;
        throw new Error("lost in the middle of a sentence");
      },
      () => {},
    );
    expect(kept.is).toBeNull();
    page.dispatchEvent(new Event("visibilitychange"));
    vi.advanceTimersByTime(AFTER + 1);
    expect(n).toBe(2);
    expect(kept.is).toBeNull();
    kept.destroy();
  });
});

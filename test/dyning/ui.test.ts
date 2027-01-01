import { existsSync, readdirSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { createElement } from "react";
import { renderToString } from "react-dom/server";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { STATIONS } from "../../lib/dyning/audio/tunes";
import { BOARDS } from "../../lib/dyning/content/boards";
import { BREAKS } from "../../lib/dyning/content/breaks";
import * as copy from "../../lib/dyning/content/copy";
import { CAST, HOME_AT, LINES } from "../../lib/dyning/content/feed";
import { FLOATS } from "../../lib/dyning/content/floats";
import { PLACES } from "../../lib/dyning/content/places";
import { WARDROBE } from "../../lib/dyning/content/wardrobe";
import { FABRICS, FACE, noLand, unpackLand, type Land, type Route, type Spot } from "../../lib/dyning/land/format";
import { atOnce } from "../../lib/dyning/land/noise";
import { createRig } from "../../lib/dyning/render/camera";
import { noSave } from "../../lib/dyning/save";
import { unpackWorld, type World } from "../../lib/dyning/sea/field";
import { createSea, setSize } from "../../lib/dyning/sea/sea";
import { makeWalkPose, newLife } from "../../lib/dyning/sim/afoot";
import { fill } from "../../lib/dyning/sim/life/gossip";
import type { DyningView, Frame, HudState, Medal, V3, Ware } from "../../lib/dyning/types";
import { createAfoot } from "../../lib/dyning/ui/afoot";
import { AFTER, TRIES, keep } from "../../lib/dyning/ui/again";
import { FLAG, REACH, makeWay, placeOf, planChart, shapeOf, toPage, type Box, type DoorSpot, type FlagSpot, type Plan } from "../../lib/dyning/ui/chart-plan";
import { Door, stands, type Caller } from "../../lib/dyning/ui/door";
import { comingTo } from "../../lib/dyning/ui/forecast";
import { boardDrawing, spell } from "../../lib/dyning/ui/glyphs";
import { bellCard, doorsOf, lostCard, marksOf, tellsLost } from "../../lib/dyning/ui/hud";
import { MINI, atHeels, dishOf, fromAfar, lightAt, onRim, rangeAt, stepped, toGlass, turnTo } from "../../lib/dyning/ui/minimap";
import { onward } from "../../lib/dyning/ui/pause";
import { Me, Phone, PhoneLying, Sea } from "../../lib/dyning/ui/phone";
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

  it("has his board beside his own mark when it lies at his heels, and not under it", () => {
    for (const size of [84, 112, 150, 168]) {
      const d = dishOf(size);
      const scale = (d.map + d.mid) / MINI.nearFoot;
      // He has whistled: it is somewhere round him, no further off than this, m.
      for (const far of [0.8, 2.5, 4.5, 9]) {
        for (let a = 0; a < 6.2; a += 0.3) {
          const [x, y] = atHeels(d, ...toGlass(d, scale, 0, Math.sin(a) * far, Math.cos(a) * far));
          // His own is some ten px from its middle to its end, and the board's is half as long.
          expect(Math.hypot(x, y - d.mid), `${far} m, ${size} px`).toBeGreaterThan(size < 130 ? 12 : 16);
          expect(Math.atan2(x, y - d.mid)).toBeCloseTo(Math.atan2(Math.sin(a), Math.cos(a)), 6);
        }
      }
      // Further away it is where it is, and the one he stands on is as well.
      const there = toGlass(d, scale, 0, 20, 30);
      expect(atHeels(d, ...there)).toEqual(there);
      expect(atHeels(d, 0, d.mid)).toEqual([0, d.mid]);
    }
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

// ---------------------------------------------------------------- the names of the four

describe("the names of the waves on the chart", () => {
  // His own door and the shop's as they stand on the island, right beside the wave that is called Plask.
  const doors: DoorSpot[] = [{ id: "shop", x: 18.8, z: -86.6 }, { id: "home", x: HOME_AT[0], z: HOME_AT[1] }];
  const all = PLACES.map((p) => p.id);
  /** What the page's own words take of it, as chart.tsx measures them. */
  async function chart(w: number, h: number, flags: readonly FlagSpot[] = [], seen: readonly string[] = all): Promise<{ plan: Plan; keep: Box[] }> {
    const shape = shapeOf(w, h);
    const list = shape === "wide" ? 250 + 0.094 * w : shape === "low" ? Math.min(0.47 * w, 440) : h - Math.max(206, Math.min(0.42 * h, 620));
    const wall = shape === "wide" ? 136 + 0.103 * w : 0;
    const side: Box = shape === "wide" ? { x: 0, y: 0, w: list + 14, h } : shape === "low" ? { x: w - list - 14, y: 0, w: list + 28, h } : { x: 0, y: h - list - 6, w, h: list + 12 };
    // The closing key, how long 500 m are, and on a big one the picture of the wave that is meant and his phone.
    const keep = [side, { x: w - 96, y: 0, w: 96, h: 92 }, { x: w - 250, y: h - 86, w: 250, h: 86 }];
    if (shape === "wide") keep.push({ x: w - wall - 14, y: 78, w: wall, h: 400 }, { x: list - 6, y: h - 153, w: 242, h: 190 });
    return { plan: planChart({ w, h, keep, list, wall, world: await world, seen, doors, flags }), keep };
  }
  /** How long each of them is in the page's own face, for letters of 1 px. */
  const LONG: Readonly<Record<string, number>> = { plask: 2.33, langdans: 4.19, strupen: 3.36, mormor: 3.46 };
  type Of = Plan["breaks"][number];
  /** How far a point is from the letters, px: along their line and across it. */
  const from = (b: Of, [dx, dy]: readonly [number, number], x: number, y: number): number => {
    const [c, s] = [Math.cos(b.curve.angle), Math.sin(b.curve.angle)];
    const [u, v] = [(x - b.at[0] - dx) * c + (y - b.at[1] - dy) * s, (y - b.at[1] - dy) * c - (x - b.at[0] - dx) * s];
    const half = (LONG[b.id] * b.size) / 2;
    return Math.hypot(Math.max(0, Math.abs(u) - half), Math.max(0, v - 0.2 * b.size, -0.74 * b.size - v));
  };
  /** Dots all over its letters. */
  const letters = (b: Of, [dx, dy]: readonly [number, number]): [number, number][] => {
    const [c, s] = [Math.cos(b.curve.angle), Math.sin(b.curve.angle)];
    const along = Array.from({ length: 21 }, (_, i) => ((i / 10 - 1) * LONG[b.id] * b.size) / 2);
    return along.flatMap((u) => [-0.74, -0.27, 0.2].map((v): [number, number] => [b.at[0] + dx + u * c - v * b.size * s, b.at[1] + dy + u * s + v * b.size * c]));
  };
  /** The outline of his arrow, whichever way he looks. */
  const ARROW = [[0, -15], [4.6, -4], [5, 1], [3.8, 10.6], [-3.8, 10.6], [-5, 1], [-4.6, -4]] as const;
  const SIZES = [[320, 568], [375, 667], [390, 664], [390, 844], [430, 932], [820, 1180], [568, 320], [667, 375], [844, 340], [844, 390], [932, 430], [720, 450], [960, 540], [1180, 820], [1240, 560], [1280, 720], [1366, 650], [1440, 810], [1920, 1080]] as const;

  it("are to be read wherever he stands: neither he nor a door nor where somebody waits is on them", async () => {
    const on: string[] = [];
    for (const [w, h] of SIZES) {
      const { plan, keep } = await chart(w, h);
      const big = plan.shape === "wide";
      const k = big ? 1.12 : 0.94;
      // All that has a name, the places where one waits for a wave, and on and round every one of the four names.
      const stands: [number, number][] = [
        ...PLACES.map((p) => toPage(plan.view, w, h, p.x, p.z)),
        ...BREAKS.map((b) => toPage(plan.view, w, h, b.peak[0], b.peak[1])),
        ...doors.map((d) => toPage(plan.view, w, h, d.x, d.z)),
        ...plan.breaks.flatMap((b) => [-60, -36, -12, 12, 36, 60].flatMap((x) => [-30, -14, 0, 14, 28].map((y): [number, number] => [b.at[0] + x, b.at[1] - b.size / 3 + y]))),
      ];
      for (const [i, [x, y]] of stands.entries()) {
        const wanted = stands[(i * 7) % stands.length];
        const way = makeWay(plan, [[x, y, REACH.him * (big ? 1.2 : 1)], [...wanted, REACH.wanted]], keep).by;
        for (const b of plan.breaks) {
          const his = Math.min(...[0, 40, 90, 135, 180, 250, 310].flatMap((a) => ARROW.map(([p, q]) => {
            const t = (a * Math.PI) / 180;
            return from(b, way[b.id], x + k * (p * Math.cos(t) - q * Math.sin(t)), y + k * (p * Math.sin(t) + q * Math.cos(t)));
          })), from(b, way[b.id], x, y));
          // Nor so near that the tip of his arrow is another stroke of a letter.
          if (his < 2.5) on.push(`${w} by ${h}: he on ${b.id} at ${x.toFixed(0)} ${y.toFixed(0)}, ${his.toFixed(1)} px`);
          for (const d of plan.doors) if (from(b, way[b.id], ...d.at) < 5) on.push(`${w} by ${h}: ${d.id} on ${b.id}`);
          if (from(b, way[b.id], ...wanted) < 7) on.push(`${w} by ${h}: the errand on ${b.id}`);
        }
      }
    }
    expect([...new Set(on)]).toEqual([]);
  });

  it("stay on the page and at their wave, and do not run into each other or under the drawer", async () => {
    const off: string[] = [];
    for (const [w, h] of SIZES) {
      const { plan, keep } = await chart(w, h);
      const hull = (b: Of, [dx, dy]: readonly [number, number]): Box => {
        const half = (LONG[b.id] * b.size) / 2;
        const [c, s] = [Math.cos(b.curve.angle), Math.abs(Math.sin(b.curve.angle))];
        return { x: b.at[0] + dx - half * c, y: b.at[1] + dy - 0.74 * b.size - half * s, w: 2 * half * c, h: 0.94 * b.size + 2 * half * s };
      };
      for (const b of plan.breaks)
        for (const x of [-50, -20, 0, 20, 50])
          for (const y of [-20, -6, 6, 20]) {
            const way = makeWay(plan, [[b.at[0] + x, b.at[1] - b.size / 3 + y, REACH.him * (plan.shape === "wide" ? 1.2 : 1)]], keep).by;
            const boxes = plan.breaks.map((q) => ({ id: q.id, box: hull(q, way[q.id]), far: Math.hypot(...way[q.id]) }));
            for (const [i, q] of boxes.entries()) {
              const name = `${w} by ${h}, he on ${b.id}: ${q.id}`;
              if (q.box.x < 0 || q.box.y < 0 || q.box.x + q.box.w > w || q.box.y + q.box.h > h) off.push(`${name} over the edge`);
              if (q.far > (plan.shape === "wide" ? 150 : 60)) off.push(`${name} is ${q.far.toFixed(0)} px away`);
              if (q.far > 0 && letters(plan.breaks[i], way[q.id]).some(([x, y]) => keep.some((o) => x > o.x && x < o.x + o.w && y > o.y && y < o.y + o.h))) off.push(`${name} under the page's own words`);
              for (const r of boxes.slice(i + 1)) if (!apart(q.box, r.box) && Math.max(q.far, r.far) > 0) off.push(`${name} on ${r.id}`);
            }
          }
    }
    expect([...new Set(off)]).toEqual([]);
  });

  it("do not move for somebody who is somewhere else, where the chart is large enough for them and the doors", async () => {
    for (const [w, h] of [[1180, 820], [1440, 810], [1920, 1080]] as const) {
      const { plan, keep } = await chart(w, h);
      const way = makeWay(plan, [[4, 4, REACH.him]], keep);
      expect(way.by, `${w} by ${h}`).toEqual({ plask: [0, 0], langdans: [0, 0], strupen: [0, 0], mormor: [0, 0] });
      expect(way.depths).toEqual(plan.depths);
    }
  });

  it("have their water to themselves wherever they go: a figure that says how deep it is is not printed under one", async () => {
    const on: string[] = [];
    for (const [w, h] of SIZES) {
      const { plan, keep } = await chart(w, h);
      for (const b of plan.breaks)
        for (const x of [-60, -36, -12, 12, 36, 60])
          for (const y of [-30, -14, 0, 14, 28]) {
            const { by, depths } = makeWay(plan, [[b.at[0] + x, b.at[1] - b.size / 3 + y, REACH.him * (plan.shape === "wide" ? 1.2 : 1)]], keep);
            // Two figures are 14 px wide and 8 high.
            for (const q of plan.breaks) for (const d of depths) if ([-7, 0, 7].some((u) => [0, -8].some((v) => from(q, by[q.id], d.x + u, d.y + v) < 1))) on.push(`${w} by ${h}, he on ${b.id}: ${d.m} under ${q.id}`);
          }
    }
    expect([...new Set(on)]).toEqual([]);
  });

  // ---------- and the posts with a flag ----------
  const LAND = process.env.DYNING_LAND ?? join(HERE, "public", "dyning", "land.v1.bin");
  describe.runIf(existsSync(LAND))("and the flags", () => {
    const posts = async (): Promise<FlagSpot[]> => (await unpackLand(Uint8Array.from(readFileSync(LAND)).buffer)).routes.map((r) => ({ id: r.id, x: r.start[0], z: r.start[2] }));
    /** The smallest telephone there is, with the browser's own bars, and every kind of page up to a large one. */
    const ALL = [[320, 568], [375, 553], [360, 640], [390, 664], [844, 340], [667, 331], [820, 1180], [1024, 1366], [720, 450], [960, 540], [1024, 768], [1180, 820], [1240, 560], [1366, 650], [1920, 1080], ...SIZES] as const;
    /** What is seen of it: the pole, and the cloth at the top of that. */
    const bits = ([x, y]: readonly [number, number], k: number): Box[] => [{ x, y: y - FLAG.h * k, w: 1, h: FLAG.h * k }, { x, y: y - FLAG.h * k, w: FLAG.w * k, h: FLAG.h * k * 0.48 }];
    const off = (of: readonly Box[], x: number, y: number): number => Math.min(...of.map((b) => Math.hypot(Math.max(b.x - x, 0, x - b.x - b.w), Math.max(b.y - y, 0, y - b.y - b.h))));
    const clear = (of: readonly Box[], others: readonly Box[]): boolean => of.every((a) => others.every((b) => apart(a, b)));

    it("are all there on every page, and are told from each other wherever he stands: on no name, on no door and not under him", async () => {
      const flags = await posts();
      const odd: string[] = [];
      for (const [w, h] of ALL) {
        for (const seen of [all, []]) {
          const { plan, keep } = await chart(w, h, flags, seen);
          const big = plan.shape === "wide";
          const k = big ? 1 : FLAG.small;
          expect(plan.flags.map((f) => f.id).sort(), `${w} by ${h}`).toEqual(flags.map((f) => f.id).sort());
          for (const f of plan.flags) {
            const spot = flags.find((q) => q.id === f.id)!;
            expect(f.post).toEqual(toPage(plan.view, w, h, spot.x, spot.z));
          }
          const stands: [number, number][] = [
            [-400, -400],
            ...plan.flags.map((f) => f.post),
            ...plan.doors.map((d) => d.at),
            ...[-120, -60, 0, 60, 120].flatMap((x) => [-200, -140, -80, -20].map((z): [number, number] => toPage(plan.view, w, h, x, z))),
            ...plan.breaks.flatMap((b) => [-30, 0, 30].map((x): [number, number] => [b.at[0] + x, b.at[1] - b.size / 3])),
          ];
          for (const [i, [x, y]] of stands.entries()) {
            const wanted = stands[(i * 7 + 3) % stands.length];
            const way = makeWay(plan, [[x, y, REACH.him * (big ? 1.2 : 1)], [...wanted, REACH.wanted]], keep);
            const name = `${w} by ${h}, he at ${x.toFixed(0)} ${y.toFixed(0)}`;
            if (way.flags.length !== flags.length) odd.push(`${name}: ${way.flags.length} flags`);
            for (const [n, f] of way.flags.entries()) {
              const b = bits(f.at, k);
              const far = Math.hypot(f.at[0] - f.post[0], f.at[1] - f.post[1]);
              // Beside its post; and where he stands or somebody waits or a name had to go, beside that.
              const alone = Math.hypot(x - f.post[0], y - f.post[1]) > 60 && Math.hypot(wanted[0] - f.post[0], wanted[1] - f.post[1]) > 60 && plan.breaks.every((q) => way.by[q.id].every((v) => v === 0));
              if (far > FLAG.aside * (alone ? 1 : 2)) odd.push(`${name}: ${f.id} is ${far.toFixed(0)} px from its post`);
              if (off(b, x, y) < (big ? 16 : 14)) odd.push(`${name}: ${f.id} under him`);
              if (off(b, ...wanted) < 8) odd.push(`${name}: ${f.id} under who waits`);
              for (const g of way.flags.slice(n + 1)) if (!clear(b, bits(g.at, k))) odd.push(`${name}: ${f.id} on ${g.id}`);
              for (const d of plan.doors) if (off(b, ...d.at) < 4) odd.push(`${name}: ${f.id} on ${d.id}`);
              if (big) for (const d of plan.doors) if (!clear(b, [{ x: d.x - (d.text.length * 7.6) / 2, y: d.y - 11, w: d.text.length * 7.6, h: 14 }])) odd.push(`${name}: ${f.id} on the word for ${d.id}`);
              for (const q of plan.breaks) if (b.some((o) => [[0, 0], [1, 0], [0, 1], [1, 1], [0.5, 0.5]].some(([u, v]) => from(q, way.by[q.id], o.x + u * o.w, o.y + v * o.h) === 0))) odd.push(`${name}: ${f.id} on ${q.id}`);
              if (b.some((o) => o.x < 0 || o.y < 0 || o.x + o.w > w || o.y + o.h > h) || !clear(b, keep)) odd.push(`${name}: ${f.id} under the page's own words`);
            }
          }
        }
      }
      expect([...new Set(odd)]).toEqual([]);
    });

    it("or none of them is, where one finds no place: then it is the small map that has them", async () => {
      const { plan, keep } = await chart(390, 664, await posts());
      const over = (x: number, z: number, r: number): Box => (([px, py]) => ({ x: px - r, y: py - r, w: r * 2, h: r * 2 }))(toPage(plan.view, plan.w, plan.h, x, z));
      const again = planChart({ w: 390, h: 664, keep: [...keep, over(-59, -367, 40)], list: 664 - 279, wall: 0, world: await world, seen: all, doors, flags: await posts() });
      expect(again.flags).toEqual([]);
      expect(makeWay(again, [[200, 100, REACH.him]], keep).flags).toEqual([]);
    });

    it("take no name and no place from the chart, and stay where they are for somebody who is somewhere else", async () => {
      const flags = await posts();
      for (const [w, h] of ALL) {
        for (const seen of [all, []]) {
          const { plan: bare } = await chart(w, h, [], seen);
          const { plan, keep } = await chart(w, h, flags, seen);
          const named = (p: Plan): string[] => p.places.map((q) => q.text).filter(Boolean).sort();
          expect(named(plan), `${w} by ${h}`).toEqual(named(bare));
          expect(plan.unknown, `${w} by ${h}`).toEqual(bare.unknown);
          expect(makeWay(plan, [[-400, -400, REACH.him]], keep).flags).toEqual(plan.flags);
        }
      }
    });

    it("are where the phone says they are", () => {
      for (const n of [13, 1]) {
        expect(copy.PHONE.moreRoutes(n, true)).toMatch(/\. The map has (them|it)\.$/);
        expect(copy.PHONE.moreRoutes(n, false)).toMatch(/\. The small map shows (one|it) when you are near\.$/);
        for (const on of [true, false]) quiet(copy.PHONE.moreRoutes(n, on));
      }
      // And it is told by what is drawn, not by how large the page is.
      const chart = readFileSync(join(HERE, "lib", "dyning", "ui", "chart.tsx"), "utf8");
      expect(chart).toMatch(/const flags = \(way \?\? plan\)\?\.flags \?\? NO_FLAGS;/);
      expect(chart).toMatch(/\{flags\.map\(/);
      expect(chart).toMatch(/<Phone [^>]*flagged=\{flags\.length > 0\}/);
    });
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
    expect(copy.promptWords({ key: "buy", name: "Sillen" }, wareOf({})).line).toBe("Buy Sillen, 1,900\u00a0kr");
  });

  it("never lets a sum end one line and its unit begin the next", () => {
    const sums = [copy.MONEY.plus(1900), copy.promptWords({ key: "buy", name: "Sillen" }, wareOf({})).line, copy.TAG.missing(862), copy.PHONE.cost(70), copy.PHONE.earned(12_400)];
    for (const { text } of LINES) {
      const said = fill(text, { money: "1,900", price: "24,999" });
      if (said && /\bkr\b/.test(said)) sums.push(said);
    }
    expect(sums.length).toBeGreaterThan(8);
    for (const s of sums) {
      expect(s).toMatch(/\d\u00a0kr\b/);
      expect(s).not.toMatch(/\d kr\b/);
    }
  });

  it("does not say buy to somebody who cannot pay for it: he can ask, and Barbro says what is missing", () => {
    for (const kind of ["board", "wear"] as const) {
      const dear = copy.promptWords({ key: "buy", name: "Sillen" }, wareOf({ kind, can: false }));
      expect(dear).toEqual({ line: "Ask about Sillen", short: "Ask" });
      expect(copy.promptWords({ key: "buy", name: "Sillen" }, wareOf({ kind })).line).toMatch(/^Buy Sillen/);
      // At night she is not there to be asked: what she would say stands on a note.
      expect(copy.promptWords({ key: "buy", name: "Sillen" }, wareOf({ kind, can: false, note: true }))).toEqual({ line: "Read about Sillen", short: "Read the note" });
      expect(copy.promptWords({ key: "buy", name: "Sillen" }, wareOf({ kind, note: true })).line).toMatch(/^Buy Sillen/);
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
    // And where that key would do something else just now, nothing is said of it.
    expect(lostCard(null).html).toContain(copy.ROUTE.lost);
    expect(lostCard(null).html).not.toContain("once more");
    expect(lostCard(null).spoken).toBe(copy.ROUTE.lost);
  });

  it("says that the clock has stopped to whoever has been at a gate, and on the board to everybody who can have it once more: nobody else tells him that the key is not the line-up's now", () => {
    for (const again of [true, false]) {
      for (const mode of ["foot", "surf"] as const) for (const gate of [1, 5]) expect(tellsLost(gate, again, mode)).toBe(true);
      // He has walked past a post, and then somewhere else.
      expect(tellsLost(0, again, "foot")).toBe(false);
      expect(tellsLost(0, again, "surf")).toBe(again);
    }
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

  it("hangs a tag on what is for sale, and its price is one piece", () => {
    vi.stubGlobal("document", { createElement: () => new Part() });
    const home = new Part();
    const afoot = createAfoot(home as unknown as HTMLElement, { calm: () => true, hands: () => "touch", room: () => ({ free: () => ({ from: 20, to: 370 }), along: (x, y) => ({ x, y }), rings: () => false }), act: () => {}, tell: () => {}, again: () => {} });
    const eye = { w: 390, h: 664, px: 700, see: () => ({ x: 0, y: 0, far: 9, ahead: true, inside: true }), rim: () => ({ x: 0, y: 0, turn: 0 }) } as unknown as Eye;
    const frame = { dt: 1 / 60, day: 0.5, events: [], man: { pos: [0, 0, 0], yaw: 0, pose: makeWalkPose() } } as unknown as Frame;
    for (const kind of ["board", "wear"] as const) {
      const ware = wareOf(kind === "board" ? { can: false } : { kind, id: "halmhatt", price: 1240, can: false });
      afoot.frame({ mode: "foot", prompt: null, ware, route: null, again: null, flow: 0, money: 50 } as unknown as HudState, frame, eye, false, null);
      const read = home.children[0].querySelector(".dy-tag").innerHTML.replace(/<[^>]*>/g, "");
      expect(read, kind).toContain(`${copy.kronor(ware.price)}\u00a0kr`);
      expect(read, kind).not.toMatch(/\d kr\b/);
    }
    afoot.destroy();
  });

  it("has a key of its own on the glass for as long as it would do something, with the route's name on it", () => {
    vi.stubGlobal("document", { createElement: () => new Part() });
    const home = new Part();
    let pressed = 0;
    const afoot = createAfoot(home as unknown as HTMLElement, { calm: () => false, hands: () => "touch", room: () => ({ free: () => ({ from: 20, to: 370 }), along: (x, y) => ({ x, y }), rings: () => false }), act: () => {}, tell: () => {}, again: () => void pressed++ });
    const eye = { w: 390, h: 844, px: 700, see: () => ({ x: 0, y: 0, far: 9, ahead: true, inside: true }), rim: () => ({ x: 0, y: 0, turn: 0 }) } as unknown as Eye;
    const frame = { dt: 1 / 60, day: 0.5, events: [], man: { pos: [0, 0, 0], yaw: 0, pose: makeWalkPose() } } as unknown as Frame;
    const show = (again: string | null, mode: "foot" | "surf" = "foot"): void => afoot.frame({ mode, prompt: null, ware: null, route: null, again, flow: 0, money: 0 } as unknown as HudState, frame, eye, false, null);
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
    // He has fallen in with his board, and is on it: for a while it is there as well.
    show("Trapporna", "surf");
    expect(key.dataset.at).toBe("in");
    show(null, "surf");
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
    const shown = [...css.matchAll(/\n([^\n{}]*\.dy-again[^\n{} ]*) \{[^}]*display: (?!none)/g)].map((m) => m[1]);
    expect(shown).toEqual(['[data-hands="touch"] .dy-again']);
    // At sea the next wave is written in that corner, and moves over for it. And the card names the key there only as long as it is there itself.
    const over = Number(/\n\[data-hands="touch"\] \.dy-hud:not\(\[data-mode="foot"\]\):has\(\.dy-again\[data-at="in"\]\) \.dy-cue \{\s*left: (\d+)px;/.exec(css)?.[1]);
    expect(over).toBeGreaterThanOrEqual(48 + 8);
    expect(css).toMatch(/\n\.dy-hud:not\(\[data-mode="foot"\]\):not\(:has\(\.dy-again\[data-at="in"\]\)\) \.dy-once \{\s*visibility: hidden;/);
    // Nor is it under a price tag that hangs in its corner: a finger on that would be a journey to the flag.
    expect(css).toMatch(/\n\.dy-afoot:has\(> \.dy-tag\[data-fixed\]\[data-at="in"\]\) > \.dy-again \{\s*visibility: hidden;/);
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
      for (const on of [true, false]) expect(copy.PHONE.moreRoutes(n, on)).toMatch(words);
    }
  });

  it("has what he was asked for on the phone before everything else, and what is on the air", () => {
    const nothing = (): void => {};
    const view = { feed: [], music: true, life: { money: 1240 } } as unknown as DyningView;
    const errand = { line: "Buns to the treetops", more: "31 of 40 left", at: null, dye: "#e08a5c", hurry: null, who: "Bagar-Lena", told: "Forty buns." };
    const heard = () => ({ station: "kvall", name: "Kvällsvågen", tune: "Wet feet" }) as const;
    const phone = (on: "kvall" | null): string =>
      renderToString(createElement(Phone, { view, errand, radio: { on, tune: nothing, onAir: heard }, day: 0.5, stoke: 2, coming: null, land: null, flagged: false, leaving: false, onClose: nothing, onBack: nothing, onWear: nothing, onRide: nothing }));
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

  it("never parts a sum from its unit, wherever one stands on it", () => {
    const nothing = (): void => {};
    const view = { feed: [], music: false, life: { ...newLife(), money: 60_000, earned: 61_500 }, save: noSave() } as unknown as DyningView;
    for (const drawn of [
      createElement(PhoneLying, { view, errand: null, day: 0.5, wide: true, onOpen: nothing }),
      createElement(Phone, { view, errand: null, radio: { on: null, tune: nothing, onAir: () => null }, day: 0.5, stoke: 2, coming: null, land: null, leaving: false, onClose: nothing, onBack: nothing, onWear: nothing, onRide: nothing }),
      createElement(Me, { view, stoke: 0, land: null }),
    ]) {
      const read = renderToString(drawn as never).replace(/<[^>]*>/g, "");
      expect(read).toContain("60,000\u00a0kr");
      expect(read).not.toMatch(/\d kr\b/);
    }
  });

  it("counts the glass floats under the name they have on the map", () => {
    const view = { life: newLife(), save: noSave() } as unknown as DyningView;
    const mine = renderToString(createElement(Me, { view, stoke: 0, land: null }));
    expect(mine).toContain(copy.MAP.floats);
    expect(mine).toContain(copy.FLOATS.count(0, FLOATS.length));
  });

  it("gives everybody a colour that the letter on it can be read on", () => {
    const sheet = readFileSync(join(HERE, "app", "(house)", "games", "surferdude", "dyning.css"), "utf8");
    const ink = /\n\.dy-face \{[^}]*\n {2}color: (#[0-9a-f]{6});/.exec(sheet)![1];
    const light = (hex: string): number => {
      const [r, g, b] = [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16) / 255).map((v) => (v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4));
      return 0.2126 * r + 0.7152 * g + 0.0722 * b + 0.05;
    };
    for (const { name, dye } of Object.values(CAST)) expect(light(dye) / light(ink), name).toBeGreaterThan(4.5);
    // And nobody is taken for somebody else.
    expect(new Set(Object.values(CAST).map((c) => c.dye)).size).toBe(Object.keys(CAST).length);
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

  it("stays where it is when a browser brings a key into view", () => {
    const sheet = readFileSync(join(HERE, "app", "(house)", "games", "surferdude", "dyning.css"), "utf8");
    // What is only hidden can be scrolled all the same, by everybody but the player, and then every word stands beside its place.
    for (const box of [".dy", ".dy-hud", ".dy-door"]) {
      const cut = [...sheet.matchAll(new RegExp(`\\n\\${box} \\{([^}]*)\\}`, "g"))].flatMap((m) => [...m[1].matchAll(/\n {2}overflow: ([^;]+);/g)].map((o) => o[1]));
      expect(cut, box).toEqual(["clip"]);
    }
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

  it("is drawn inside its own column: the last one on its way ends where the words above it end", async () => {
    const w = await world;
    const out: string[] = [];
    for (let time = 700; time < 900; time += 1.7) {
      // As the sea has it, and as it is when the game has said when the big one comes, a little sooner or a little later.
      for (const by of [0, -6, 6]) {
        const plain = comingTo(w, time);
        const all = by ? comingTo(w, time, plain.map((c) => ({ break: c.id, seconds: Math.max(1, c.big.seconds + by), height: c.big.height }))) : plain;
        const drawn = renderToString(createElement(Sea, { coming: all }));
        const [, wide] = /viewBox="0 0 (\d+) 44"/.exec(drawn)!.map(Number);
        const waves = [...drawn.matchAll(/<path d="([^"]+)"/g)];
        expect(waves).toHaveLength(4);
        for (const [i, [, d]] of waves.entries()) {
          const xs = d.match(/-?[\d.]+/g)!.map(Number).filter((_, k) => k % 2 === 0);
          if (Math.min(...xs) < 0 || Math.max(...xs) > wide) out.push(`${all[i].id} at ${time.toFixed(1)}: from ${Math.min(...xs)} to ${Math.max(...xs)} of ${wide}`);
          // And none is left out to have it so: all that come within the time that is on the page.
          const [drawnOnes, come] = [(d.split("C").length - 1) / 2, all[i].waves.filter((v) => v.seconds <= 104).length];
          if (drawnOnes !== come) out.push(`${all[i].id} at ${time.toFixed(1)}: ${drawnOnes} of ${come}`);
        }
        for (const [, cx, r] of drawn.matchAll(/<circle cx="([\d.]+)" cy="[\d.]+" r="([\d.]+)"/g)) if (Number(cx) - Number(r) < 0 || Number(cx) + Number(r) > wide) out.push(`the sun at ${cx} of ${wide}`);
      }
    }
    expect(out.slice(0, 6)).toEqual([]);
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

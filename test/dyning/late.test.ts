/**
 * What comes after the first load (lib/dyning/load.ts, loadRest): each of
 * those files can come first, last, late, never, or when nobody is there
 * any more. A phone goes through a tunnel; somebody shuts the page while
 * the people are still on their way. Whatever the line does, the game has
 * in the end what there is to be had, and is given nothing once it is gone.
 */
import { deflateRawSync } from "node:zlib";
import type * as THREE from "three";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { BOARDS } from "@/lib/dyning/content/boards";
import { packLamplight } from "@/lib/dyning/land/lamplight";
import { districts, loadRest, type Rest } from "@/lib/dyning/load";
import { settled } from "@/lib/dyning/render/light";

/** Every wait in here is so many times shorter than it says. */
const QUICK = 400;
const later = globalThis.setTimeout;
/** Until so many of the game's own seconds have gone by. */
const wait = (seconds: number): Promise<void> => new Promise((on) => later(on, (seconds * 1000) / QUICK));
/** Until it is so, or has not been for a long while. */
async function until(so: () => boolean, seconds = 1200): Promise<void> {
  for (const end = performance.now() + (seconds * 1000) / QUICK; !so() && performance.now() < end; ) await new Promise((on) => later(on, 1));
}

/** The smallest model there is: a scene with nothing in it. */
function model(): ArrayBuffer {
  const text = JSON.stringify({ asset: { version: "2.0" }, scene: 0, scenes: [{ nodes: [] }] });
  const json = new TextEncoder().encode(text.padEnd(Math.ceil(text.length / 4) * 4, " "));
  const out = new Uint8Array(20 + json.length);
  const head = new DataView(out.buffer);
  [0x46546c67, 2, out.length, json.length, 0x4e4f534a].forEach((v, i) => head.setUint32(i * 4, v, true));
  out.set(json, 20);
  return out.buffer;
}
/** And the smallest district: no cells, and nothing at all, deflated. */
function mesh(): ArrayBuffer {
  const json = new TextEncoder().encode(JSON.stringify({ v: 1, cells: [], puts: [] }));
  const out = new Uint8Array(8 + json.length + 2);
  out.set([68, 89, 77, 49]);
  new DataView(out.buffer).setUint32(4, json.length, true);
  out.set(json, 8);
  out.set([3, 0], 8 + json.length);
  return out.buffer;
}

/** And an island without a lamp. */
function dark(): Uint8Array<ArrayBuffer> {
  const { head, body } = packLamplight({ x: 0, z: 0, step: 1, nx: 1, nz: 1, light: new Uint8Array(4), out: [] });
  return new Uint8Array(Buffer.concat([head, deflateRawSync(body)]));
}

type Answer = "comes" | "breaks" | "missing" | "rubbish";
const body = (url: string): BodyInit => (url.endsWith(".glb") ? model() : url.includes("lamplight") ? dark() : mesh());
/** A line, and what it has been asked for. `how` is asked each time how it answers. */
function line(how: (url: string) => Answer) {
  const seen = { asked: [] as string[], most: 0 };
  let open = 0;
  vi.stubGlobal("fetch", async (url: string, o: { signal?: AbortSignal } = {}): Promise<Response> => {
    if (o.signal?.aborted) throw new DOMException("aborted", "AbortError");
    seen.asked.push(url);
    seen.most = Math.max(seen.most, ++open);
    try {
      await new Promise<void>((on, off) => {
        o.signal?.addEventListener("abort", () => off(new DOMException("aborted", "AbortError")));
        later(on, 1);
      });
      const is = how(url);
      if (is === "breaks") throw new TypeError("Failed to fetch");
      if (is === "missing") return new Response("not here", { status: 404 });
      return new Response(is === "rubbish" ? "<!doctype html>" : body(url));
    } finally {
      open--;
    }
  });
  return seen;
}

/** Everything that is handed over, by name. */
function taker(): { came: string[]; rest: Rest } {
  const came: string[] = [];
  const got = (name: string) => (): void => void came.push(name);
  const rest: Rest = {
    lamplight: got("lamplight"), things: got("things"), district: (name) => void came.push(name), litter: got("litter"), wear: got("wear"),
    mopeds: got("mopeds"), people: got("people"), errands: got("errands"), board: (id) => void came.push(id),
  };
  return { came, rest };
}

const DISTRICTS = ["coast", "town_low", "town_high", "forest", "mountain", "headland"];
const HIS = BOARDS[0].id;
const EVERYTHING = ["lamplight", "things", ...DISTRICTS, "litter", "wear", "mopeds", "people", "errands", ...BOARDS.map((b) => b.id).filter((id) => id !== HIS)].sort();
/** He stands in the first of them, and each of the others is a kilometre further off. */
const away = (name: string, x: number): number => Math.abs(DISTRICTS.indexOf(name) * 1000 - x);

describe("what comes after the first load", () => {
  let gone = new AbortController();
  let x = 0;
  const begin = (rest: Rest, reach = Infinity): Promise<void> => loadRest({ at: () => ({ x, z: 0 }), his: HIS, away, reach }, rest, gone.signal);

  beforeEach(() => {
    gone = new AbortController();
    x = 0;
    vi.stubGlobal("setTimeout", (f: () => void, ms = 0) => later(f, ms / QUICK));
    vi.stubGlobal("requestAnimationFrame", (f: (t: number) => void) => later(() => f(performance.now()), 0));
    vi.spyOn(console, "warn").mockImplementation(() => {});
  });
  afterEach(() => {
    gone.abort();
    vi.unstubAllGlobals();
    vi.restoreAllMocks();
  });

  it("comes one after the other, each once, and first of all where he is", async () => {
    const seen = line(() => "comes");
    const { came, rest } = taker();
    await begin(rest);
    expect([...came].sort()).toEqual(EVERYTHING);
    expect(new Set(seen.asked).size).toBe(seen.asked.length);
    expect(seen.most).toBe(1);
    expect(came.indexOf("coast")).toBeLessThan(3);
    // The one he came with he has.
    expect(seen.asked.filter((u) => u.includes(`board-${HIS}.`))).toEqual([]);
  });

  it("dresses the street once it stands there, before anything lies on it, and asks for the clothes again when the line breaks", async () => {
    const photographs = "/dyning/surfaces-512.v3.bin";
    for (const breaks of [false, true]) {
      let up = !breaks;
      gone = new AbortController();
      line((url) => (up || url !== photographs ? "comes" : "breaks"));
      const { came, rest } = taker();
      rest.surfaces = (file) => void came.push(file.byteLength > 0 ? "surfaces" : "nothing");
      void loadRest({ at: () => ({ x, z: 0 }), his: HIS, away, reach: Infinity, surfaces: photographs }, rest, gone.signal);
      await until(() => came.length >= EVERYTHING.length);
      if (breaks) expect(came).not.toContain("surfaces");
      else expect(came.slice(0, 5)).toEqual(["lamplight", "things", "coast", "surfaces", "litter"]);
      up = true;
      await until(() => came.length > EVERYTHING.length);
      expect([...came].sort()).toEqual([...EVERYTHING, "surfaces"].sort());
      gone.abort();
    }
  });

  it("is not asked for on the line again by a page that has had it: after a lost picture there may be no line", async () => {
    const once = "/dyning/once.bin";
    const how: (RequestCache | undefined)[] = [];
    vi.stubGlobal("fetch", async (url: string, o: RequestInit = {}): Promise<Response> => {
      if (url === once) how.push(o.cache);
      return new Response(body(url));
    });
    for (let n = 0; n < 2; n++) await loadRest({ at: () => ({ x, z: 0 }), his: HIS, away, reach: Infinity, surfaces: once }, taker().rest, gone.signal);
    expect(how).toEqual(["default", "force-cache"]);
  });

  it("comes all the same when there was no line for a minute", async () => {
    let up = false;
    const seen = line(() => (up ? "comes" : "breaks"));
    const { came, rest } = taker();
    void begin(rest);
    await wait(60);
    expect(came).toEqual([]);
    // Asked now and then, and not as fast as one can be told no.
    expect(seen.asked.length).toBeLessThan(60);
    up = true;
    await until(() => came.length >= EVERYTHING.length);
    expect([...came].sort()).toEqual(EVERYTHING);
    expect(seen.most).toBe(1);
  });

  it("goes on without what is not there", async () => {
    const seen = line((url) => (/people|land-coast/.test(url) ? "missing" : "comes"));
    const { came, rest } = taker();
    void begin(rest);
    const want = EVERYTHING.filter((n) => n !== "people" && n !== "coast");
    await until(() => came.length >= want.length);
    expect([...came].sort()).toEqual(want);
    // And nobody is asked five times a second for something he does not have.
    const asked = seen.asked.length;
    await wait(60);
    expect(seen.asked.length - asked).toBeLessThan(12);
  });

  it("goes on when somebody cannot use what came, and does not have it brought a second time", async () => {
    const seen = line((url) => (/near|land-coast/.test(url) ? "rubbish" : "comes"));
    const { came, rest } = taker();
    rest.mopeds = () => {
      throw new Error("no wheels in it");
    };
    rest.district = (name) => {
      if (name === "forest") throw new Error("no room for it");
      came.push(name);
    };
    await begin(rest);
    expect([...came].sort()).toEqual(EVERYTHING.filter((n) => !["mopeds", "forest", "coast", "litter"].includes(n)));
    expect(new Set(seen.asked).size).toBe(seen.asked.length);
  });

  it("does not let one that never comes stand in the way of the others", async () => {
    const seen = line((url) => (/props|land-coast/.test(url) ? "breaks" : "comes"));
    const { came, rest } = taker();
    void begin(rest);
    const want = EVERYTHING.filter((n) => n !== "things" && n !== "coast");
    await until(() => came.length >= want.length, 300);
    expect([...came].sort()).toEqual(want);
    // And it is asked for as somebody asks who has other things to do.
    const asked = seen.asked.length;
    await wait(120);
    expect(seen.asked.length - asked).toBeLessThan(40);
  });

  it("hands over nothing and asks for nothing once the game is gone", async () => {
    for (const after of [0, 1, 4, 9, 14]) {
      gone = new AbortController();
      const seen = line(() => "comes");
      const { came, rest } = taker();
      const all = begin(rest);
      await until(() => came.length >= after);
      gone.abort();
      const had = came.length;
      const asked = seen.asked.length;
      await all;
      await wait(20);
      expect(came.length).toBe(had);
      expect(seen.asked.length).toBe(asked);
    }
  });

  it("brings a district nobody goes near when somebody does", async () => {
    line(() => "comes");
    const { came, rest } = taker();
    void begin(rest, 240);
    await until(() => came.length >= EVERYTHING.length - 5);
    await wait(10);
    expect(came.filter((n) => DISTRICTS.includes(n))).toEqual(["coast"]);
    x = 3000;
    await until(() => came.includes("forest"));
    await wait(10);
    expect(came.filter((n) => DISTRICTS.includes(n))).toEqual(["coast", "forest"]);
  });
});

describe("how far it is to a district", () => {
  it("is nothing inside one of its cells, and for ever to one that has none", () => {
    const far = districts({ cells: [{ id: "coast/2_1", far: true, parts: [] }] });
    expect(far("coast", 70, 40)).toBe(0);
    expect(far("coast", 96 + 30, 64 + 40)).toBeCloseTo(50, 5);
    expect(far("forest", 0, 0)).toBe(Infinity);
  });
});

describe("whoever waits for the card to have made its programs", () => {
  it("does not wait for ever when the picture is taken away meanwhile", async () => {
    // Asked about a program of a picture that is gone, one browser says it is ready, and another says nothing at all.
    const program = { isReady: () => null };
    let lost = false;
    const card = { properties: { get: () => ({ currentProgram: program }) }, getContext: () => ({ isContextLost: () => lost }) };
    let over = false;
    void settled(card as unknown as THREE.WebGLRenderer, [{} as THREE.Material]).then(() => (over = true));
    await new Promise((on) => later(on, 40));
    expect(over).toBe(false);
    lost = true;
    await until(() => over);
    expect(over).toBe(true);
  });
});

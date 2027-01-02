/**
 * The drawn sea on a page: `createSwells(host)` fills the host with it.
 *
 * It runs in a worker where the browser can do that, because it has to
 * move while the page is at its busiest, unpacking a world. Otherwise the
 * page draws it.
 *
 * The heading stands in the water. It is a real heading in the page, in
 * the page's own type; this takes a picture of it, letter by letter where
 * the browser put them, draws that in the sea instead, and tells the page
 * (`onWord`) so that it can stop showing its own. Whoever cannot see the
 * picture still has the heading.
 */
import { runSwells, type Runner, type SwellsMessage, type SwellsTold } from "./swells-run";

export type SwellsOptions = {
  /** The word in the water. Without one there is only the sea. */
  heading?: HTMLElement | null;
  /** How high the near water stands at first, 0..1. */
  level?: number;
  /** One still picture: for those who asked for less motion. */
  still?: boolean;
  /** No swell at all. */
  flat?: boolean;
  /** The first picture is on the screen. */
  onPaint?(): void;
  /** The heading is in the picture that is on the screen: the page can stop showing its own. */
  onWord?(): void;
};

export type Swells = {
  /** How far along, 0..1: the near water rises to it. */
  setLevel(to: number): void;
  setFlat(on: boolean): void;
  /** Read the heading again: its words, size or place have changed. */
  readHeading(): void;
  /** Let the near water sink and the picture go. Fading the host out is the page's part. */
  leave(ms: number): Promise<void>;
  destroy(): void;
};

type Picture = { image: HTMLCanvasElement; x: number; y: number; w: number; h: number; base: number; em: number };

/**
 * Whether this browser can have the sea painted off the page's thread. WebKit on Linux (GNOME Web) cannot, whatever it says: its
 * canvas lives on the graphics card there, and while the page draws a world of its own its process goes down with it, in every
 * second visit (2.52: GrResourceCache::notifyARefCntReachedZero). Apple's WebKit draws its canvases with something else.
 */
export function bearsWorker(agent: string): boolean {
  return !(/Linux/.test(agent) && /AppleWebKit/.test(agent) && !/Chrom/.test(agent));
}

/** The heading as the browser has set it, glyph by glyph: so the picture lies exactly over the words. */
function photograph(heading: HTMLElement, host: HTMLElement, dpr: number): Picture | null {
  const style = getComputedStyle(heading);
  const em = Number.parseFloat(style.fontSize);
  if (!(em > 0)) return null;
  const home = host.getBoundingClientRect();
  const box = heading.getBoundingClientRect();
  if (box.width < 1) return null;
  const pad = Math.ceil(em * 0.12);
  const x = Math.floor(box.left - home.left - pad);
  const y = Math.floor(box.top - home.top - pad);
  const w = Math.ceil(box.width + pad * 2 + em * 0.1);
  const h = Math.ceil(box.height + pad * 2 + em * 0.2);
  const image = document.createElement("canvas");
  image.width = Math.round(w * dpr);
  image.height = Math.round(h * dpr);
  const c = image.getContext("2d");
  if (!c) return null;
  c.scale(image.width / w, image.height / h);
  c.font = `${style.fontStyle} ${style.fontWeight} ${style.fontSize} ${style.fontFamily}`;
  c.fillStyle = style.getPropertyValue("--dy-word").trim() || "#fff8ec";
  c.textBaseline = "alphabetic";
  const up = c.measureText("Hg").fontBoundingBoxAscent;
  const range = document.createRange();
  let base = 0;
  const walk = document.createTreeWalker(heading, NodeFilter.SHOW_TEXT);
  for (let node = walk.nextNode(); node; node = walk.nextNode()) {
    const text = node.textContent ?? "";
    for (let i = 0; i < text.length; i++) {
      if (text[i].trim() === "") continue;
      range.setStart(node, i);
      range.setEnd(node, i + 1);
      const r = range.getBoundingClientRect();
      base = r.top - home.top + up;
      c.fillText(text[i], r.left - home.left - x, base - y);
    }
  }
  return base ? { image, x, y, w, h, base, em } : null;
}

export function createSwells(host: HTMLElement, opts: SwellsOptions = {}): Swells {
  const sheet = (): HTMLCanvasElement => {
    const c = document.createElement("canvas");
    c.className = "dy-swells";
    c.setAttribute("aria-hidden", "true");
    host.prepend(c);
    return c;
  };
  let canvas = sheet();

  const off: (() => void)[] = [];
  let worker: Worker | null = null;
  let runner: Runner | null = null;
  let done = false;
  let painted = false;
  let gone: (() => void) | null = null;
  let size = "";
  /** What it was last told about each thing that lasts, in case somebody else has to take the brush. */
  const known = new Map<SwellsMessage["k"], SwellsMessage>();

  const told = (what: SwellsTold): void => {
    if (done) return;
    if (what === "painted") {
      painted = true;
      canvas.dataset.on = "1";
      opts.onPaint?.();
    } else if (what === "word") opts.onWord?.();
    else gone?.();
  };
  /** On the page itself: there is no worker here, or the one there was never came. A canvas that has been handed over is not to be had back. */
  const here = (): void => {
    worker?.terminate();
    if (worker) {
      worker = null;
      canvas.remove();
      canvas = sheet();
    }
    runner = runSwells(canvas, told);
    for (const m of known.values()) runner.tell(m);
    size = "";
    measure();
  };

  if (typeof Worker === "function" && typeof OffscreenCanvas === "function" && typeof canvas.transferControlToOffscreen === "function" && bearsWorker(navigator.userAgent)) {
    try {
      const w = new Worker(new URL("./swells.worker.ts", import.meta.url), { type: "module" });
      worker = w;
      w.onmessage = (e: MessageEvent<SwellsTold>) => told(e.data);
      w.onerror = () => {
        if (!done && !painted && worker === w) here();
      };
      const handed = canvas.transferControlToOffscreen();
      w.postMessage({ canvas: handed }, [handed]);
    } catch {
      // Taken care of below: with no runner and no working worker, the page draws it.
      worker?.terminate();
      worker = null;
      canvas.remove();
      canvas = sheet();
    }
  }

  const tell = (m: SwellsMessage, move: Transferable[] = []): void => {
    if (done) return;
    if (m.k === "size" || m.k === "level" || m.k === "still" || m.k === "flat" || m.k === "sleep") known.set(m.k, m);
    if (worker) worker.postMessage(m, move);
    else runner?.tell(m);
  };

  // ---------- its size, and the word in it ----------
  let asked = 0;
  const readHeading = (): void => {
    const heading = opts.heading;
    if (!heading) return;
    const turn = ++asked;
    const font = getComputedStyle(heading);
    // The type may still be on its way: the picture has to be taken in the right one. Only the first family is
    // asked for: the ones after it are the reader's own, and a browser that lacks one of those says no to them all.
    const family = font.fontFamily.split(",")[0];
    void Promise.resolve(document.fonts?.load(`${font.fontWeight} 40px ${family}`, heading.textContent ?? ""))
      .catch(() => {})
      .then(async () => {
        if (done || turn !== asked || !heading.isConnected) return;
        const p = photograph(heading, host, Math.min(2, window.devicePixelRatio || 1));
        if (!p) return;
        if (worker) {
          const image = await createImageBitmap(p.image);
          if (done || turn !== asked) return image.close();
          tell({ k: "word", word: { ...p, image } }, [image]);
        } else tell({ k: "word", word: p });
      });
  };
  const measure = (): void => {
    const w = host.clientWidth;
    const h = host.clientHeight;
    const dpr = window.devicePixelRatio || 1;
    const now = `${w} ${h} ${dpr}`;
    if (w < 1 || h < 1 || now === size) return;
    size = now;
    tell({ k: "size", w, h, dpr });
    readHeading();
  };
  if (!worker) runner = runSwells(canvas, told);
  if (opts.still) tell({ k: "still", on: true });
  if (opts.flat) tell({ k: "flat", on: true });
  tell({ k: "level", to: opts.level ?? 0, now: true });
  measure();
  const watch = new ResizeObserver(measure);
  watch.observe(host);
  off.push(() => watch.disconnect());

  // ---------- a finger or a mouse ----------
  const listen = <K extends keyof WindowEventMap>(type: K, f: (e: WindowEventMap[K]) => void): void => {
    window.addEventListener(type, f, { passive: true });
    off.push(() => window.removeEventListener(type, f));
  };
  if (!opts.still) {
    const at = (e: PointerEvent): { x: number; y: number } => {
      const r = host.getBoundingClientRect();
      return { x: e.clientX - r.left, y: e.clientY - r.top };
    };
    listen("pointermove", (e) => tell({ k: "point", ...at(e) }));
    listen("pointerdown", (e) => {
      const p = at(e);
      tell({ k: "point", ...p });
      tell({ k: "splash", x: p.x });
    });
    const lift = (e: PointerEvent): void => {
      if (e.pointerType !== "mouse") tell({ k: "off" });
    };
    listen("pointerup", lift);
    listen("pointercancel", lift);
    const leaveDoc = (): void => tell({ k: "off" });
    document.documentElement.addEventListener("pointerleave", leaveDoc);
    off.push(() => document.documentElement.removeEventListener("pointerleave", leaveDoc));
    const hide = (): void => tell({ k: "sleep", on: document.hidden });
    document.addEventListener("visibilitychange", hide);
    off.push(() => document.removeEventListener("visibilitychange", hide));
  }

  return {
    setLevel(to) {
      tell({ k: "level", to });
    },
    setFlat(on) {
      tell({ k: "flat", on });
    },
    readHeading,
    leave(ms) {
      return new Promise((resolve) => {
        let over = false;
        const end = (): void => {
          if (over) return;
          over = true;
          resolve();
        };
        gone = end;
        // A sleeping tab paints nothing and would never say so.
        window.setTimeout(end, ms + 400);
        tell({ k: "leave", ms });
      });
    },
    destroy() {
      if (done) return;
      tell({ k: "end" });
      done = true;
      for (const f of off) f();
      worker?.terminate();
      canvas.remove();
    },
  };
}

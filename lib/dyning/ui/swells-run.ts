/**
 * The drawn sea's clock: eases what it is told, paints, and draws coarser
 * when the machine cannot keep up. The same code runs in the worker and,
 * where there is none, on the page itself; everything it is told is a
 * plain message, so the two cannot drift apart.
 */
import { createBeat } from "../pace";
import { createPainter, type Ctx, type Moment } from "./swells-paint";

export type SwellsWord = { image: ImageBitmap | HTMLCanvasElement | OffscreenCanvas; x: number; y: number; w: number; h: number; base: number; em: number };

export type SwellsMessage =
  | { k: "size"; w: number; h: number; dpr: number }
  | { k: "word"; word: SwellsWord | null }
  /** How high the near water should stand, 0..1. It gets there in its own time. */
  | { k: "level"; to: number; now?: boolean }
  | { k: "point"; x: number; y: number }
  /** The pointer has gone. */
  | { k: "off" }
  /** Something dropped in. */
  | { k: "splash"; x: number }
  /** Not a wave in sight. */
  | { k: "flat"; on: boolean }
  /** One still picture instead of a moving one. */
  | { k: "still"; on: boolean }
  | { k: "leave"; ms: number }
  /** Nobody is looking: stop, or go on. */
  | { k: "sleep"; on: boolean }
  | { k: "end" };

/** The first picture is up; the word stands in it, all the way in; it has let go of the page. */
export type SwellsTold = "painted" | "word" | "gone";

export type Runner = { tell(m: SwellsMessage): void };

/** It opens on a moment that is known to look well. */
const OPENING = 36.4;
/** No finer than this: the sea is soft, and only the letters would know. */
const FINEST = 2;

export function runSwells(canvas: HTMLCanvasElement | OffscreenCanvas, tell: (what: SwellsTold) => void): Runner {
  const ctx = canvas.getContext("2d", { alpha: true }) as Ctx | null;
  if (!ctx) return { tell() {} };
  const painter = createPainter(ctx);
  const raf: (f: (t: number) => void) => number =
    typeof requestAnimationFrame === "function" ? (f) => requestAnimationFrame(f) : (f) => setTimeout(() => f(performance.now()), 16) as unknown as number;
  const caf: (id: number) => void = typeof cancelAnimationFrame === "function" ? (id) => cancelAnimationFrame(id) : (id) => clearTimeout(id);

  const beat = createBeat();
  const m: Moment = { time: OPENING, dt: 0, level: 0, px: 0, py: 0, vx: 0, vy: 0, touch: 0, word: 0, leave: 0, flat: 0 };
  let w = 0;
  let h = 0;
  let dpr = 1;
  /** It has been given another size, and the canvas has not. */
  let other = false;
  /** How coarse: 1 is one dot for each of the screen's. */
  let grain = 1;
  let id = 0;
  let last = 0;
  let still = false;
  let asleep = false;
  let ended = false;
  let painted = false;
  let worded = false;
  let level = 0;
  let sink = 0;
  let hasWord = false;
  let flat = 0;
  let here = false;
  let atX = 0;
  let atY = 0;
  let wasX = 0;
  let wasY = 0;
  let leaving = 0;
  let left = 0;
  let slow = 0;
  let counted = 0;

  /** This empties the canvas: a picture has to follow at once. And its sky is painted afresh, which says nothing of what an ordinary picture takes (judge). */
  const fit = (): void => {
    other = false;
    counted = slow = 0;
    const d = Math.min(FINEST, dpr) * grain;
    canvas.width = Math.round(w * d);
    canvas.height = Math.round(h * d);
    painter.resize(w, h, canvas.width / w);
  };

  const step = (dt: number): void => {
    m.dt = dt;
    m.time += dt;
    // The water climbs like water: slow to start, slow to stop, and never past where it should be.
    const pull = (level - m.level) * 5.2 - sink * 4.4;
    sink += pull * dt;
    m.level += sink * dt;
    m.word += ((hasWord ? 1 : 0) - m.word) * (1 - Math.exp(-dt * 3.4));
    m.flat += (flat - m.flat) * (1 - Math.exp(-dt * 0.9));
    m.touch += ((here ? 1 : 0) - m.touch) * (1 - Math.exp(-dt * (here ? 7 : 1.6)));
    if (dt > 0) {
      m.vx = (atX - wasX) / dt;
      m.vy = (atY - wasY) / dt;
    }
    wasX = m.px = atX;
    wasY = m.py = atY;
    if (leaving > 0) {
      left += (dt * 1000) / leaving;
      const t = Math.min(1, left);
      m.leave = t * t * (3 - 2 * t);
    }
  };

  /** Three slow stretches in a row and the picture gets coarser. It is not made finer again: that would only swing. */
  const judge = (gap: number): void => {
    if (gap > 0.2) return;
    counted++;
    if (gap > 0.026) slow++;
    if (counted < 36) return;
    if (slow > 22 && grain > 0.4) {
      grain *= 0.76;
      other = true;
    }
    counted = 0;
    slow = 0;
  };

  const draw = (): void => {
    if (w < 1 || h < 1) return;
    if (other) fit();
    painter.paint(m);
    if (!painted) {
      painted = true;
      tell("painted");
    }
    if (hasWord && !worded && m.word > 0.97) {
      worded = true;
      tell("word");
    }
  };

  const frame = (now: number): void => {
    id = 0;
    if (ended || asleep || still) return;
    if (!beat.due(now)) {
      id = raf(frame);
      return;
    }
    const gap = last ? (now - last) / 1000 : 1 / 60;
    last = now;
    judge(gap);
    step(Math.min(0.05, gap));
    draw();
    if (leaving > 0 && left >= 1) {
      ended = true;
      tell("gone");
      return;
    }
    id = raf(frame);
  };

  const wake = (): void => {
    if (ended) return;
    if (still) {
      // Everything where it is going, at once, and one picture of it.
      m.level = level;
      m.word = hasWord ? 1 : 0;
      m.flat = flat;
      m.dt = 0;
      m.touch = 0;
      draw();
      return;
    }
    if (!id && !asleep) {
      last = 0;
      id = raf(frame);
    }
  };

  return {
    tell(msg) {
      switch (msg.k) {
        case "size":
          w = msg.w;
          h = msg.h;
          dpr = msg.dpr;
          // The canvas has it with the next picture and not before: until then the last one is there, stretched, and that is better than nothing.
          other = true;
          if (still) wake();
          break;
        case "word":
          hasWord = msg.word !== null;
          // Before the first picture there is nothing for it to come up out of: the page's own word is still standing there.
          if (hasWord && !painted) m.word = 1;
          painter.setWord(msg.word);
          if (still) wake();
          break;
        case "level":
          level = msg.to;
          if (msg.now) {
            m.level = level;
            sink = 0;
          }
          if (still) wake();
          break;
        case "point":
          if (!here) {
            wasX = msg.x;
            wasY = msg.y;
          }
          here = true;
          atX = msg.x;
          atY = msg.y;
          break;
        case "off":
          here = false;
          break;
        case "splash":
          painter.splash(msg.x, 1.5);
          break;
        case "flat":
          flat = msg.on ? 1 : 0;
          if (still) wake();
          break;
        case "still":
          still = msg.on;
          if (id) caf(id);
          id = 0;
          break;
        case "leave":
          leaving = Math.max(1, msg.ms);
          left = 0;
          if (still) {
            ended = true;
            tell("gone");
          }
          break;
        case "sleep":
          asleep = msg.on;
          if (asleep && id) {
            caf(id);
            id = 0;
          }
          break;
        case "end":
          ended = true;
          if (id) caf(id);
          id = 0;
          return;
      }
      if (!still) wake();
    },
  };
}

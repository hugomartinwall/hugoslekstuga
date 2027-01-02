/**
 * Two thumbs on glass.
 *
 * The left one may come down anywhere on its half: the stick is wherever it
 * lands, and comes along when it is pulled too far. At sea it turns the
 * board, and the right one holds a ring: hold to crouch, let go to spring.
 * On land the stick is a way to go, and how far out it is held is how fast;
 * past its rim he runs, and goes on running until he stops. The right half
 * is the view: drag and it turns, flick and it glides out. Within reach of
 * that thumb lie four keys, and a thumb that came down on one of them can
 * slide off it and look round while it is still held.
 *
 * All of it is drawn here, as plain page elements under the root, and is
 * all but gone until a thumb is on it. Each thumb is one pointer and keeps
 * what it began with until it is lifted, so a palm or a tap on a key in the
 * corner changes nothing.
 *
 * The key for the thing here is only there when there is a thing here: the
 * page writes what it does on the root (`data-act="Climb on"`), and takes
 * it off again.
 */
import type { Hands, Mode, TouchPad } from "../types";
import { HELD, letGo, LOOK, noSteps, STICK, STROLL, stroll, thumb, thumbLook, type Room } from "./hands";
import { mark } from "./marks";

export type TouchHooks = { playing(): boolean; onUse(): void };

export type Touch = {
  readonly pad: TouchPad;
  readonly state: Hands;
  step(dt: number): void;
  /** He is on his board now, or on his feet. `first`: from the start, and what is held is held. */
  turn(mode: Mode, first?: boolean): void;
  rest(): void;
  detach(): void;
};

/** As fast as he folds down (TUNE.crouchRate): the arc is full when he is. */
const FILL = 5.5;
const RING = 52;

export type ThumbKey = "jump" | "down" | "act" | "board";
const KEYS: readonly ThumbKey[] = ["jump", "down", "act", "board"];
/** A thumb is wider than a key is round: so much beside it still counts, px. */
const NEAR = 12;
/** A thumb on a key that has gone this far has left it to look round, px. */
const SLIDE = 13;

const PICTURE = `
<div class="dy-stick" data-at="rest"><i class="dy-stick-rim"></i><i class="dy-stick-nub"></i></div>
<div class="dy-ring" data-at="rest"><i class="dy-ring-wave"></i>
<svg viewBox="-60 -60 120 120" aria-hidden="true"><circle class="dy-ring-core" r="40"/><circle class="dy-ring-rim" r="${RING}"/><circle class="dy-ring-arc" r="${RING}" pathLength="1" stroke-dasharray="1" stroke-dashoffset="1" transform="rotate(-90)"/></svg></div>
${KEYS.map((k) => `<div class="dy-tap" data-key="${k}" data-at="rest">${mark(k)}${k === "act" ? `<span class="dy-tap-word"></span>` : ""}</div>`).join("")}`;

/** Something of the page's own is under the finger: not a thumb, then. */
const isControl = (t: EventTarget | null): boolean => t instanceof Element && t.closest("a,button,input,label,[role=dialog]") !== null;

/** A thumb on the half that looks: on a key, on the view, or first the one and then the other. `at` is the time of the game when it last moved, s, and `when` the browser's, ms. */
type Right = { id: number; key: ThumbKey | null; look: boolean; x0: number; y0: number; x: number; y: number; at: number; when: number; vx: number; vy: number };

export function createTouch(root: HTMLElement, hooks: TouchHooks): Touch {
  const pad: TouchPad = { steer: 0, lean: 0, crouch: false, active: false };
  const foot = noSteps();
  const state: Hands = { surf: pad, foot };
  const layer = document.createElement("div");
  layer.className = "dy-thumbs";
  layer.setAttribute("aria-hidden", "true");
  layer.innerHTML = PICTURE;
  layer.dataset.mode = "surf";
  root.append(layer);
  const stick = layer.querySelector<HTMLElement>(".dy-stick")!;
  const nub = layer.querySelector<HTMLElement>(".dy-stick-nub")!;
  const ring = layer.querySelector<HTMLElement>(".dy-ring")!;
  const arc = layer.querySelector<SVGCircleElement>(".dy-ring-arc")!;
  const wave = layer.querySelector<HTMLElement>(".dy-ring-wave")!;
  const word = layer.querySelector<HTMLElement>(".dy-tap-word")!;
  const taps = new Map(KEYS.map((k) => [k, layer.querySelector<HTMLElement>(`[data-key="${k}"]`)!]));

  let mode: Mode = "surf";
  /** Where it came down (that is the middle of the stick), and where it is now. */
  let left: { id: number; x: number; y: number; nx: number; ny: number } | null = null;
  let right: number | null = null;
  let hold: Right[] = [];
  /** Keys that were pressed since the last frame, and let go of again already, perhaps. */
  const tapped = new Set<ThumbKey>();
  let run = false;
  let wordWas = "";
  let turnX = 0;
  let turnY = 0;
  /** What is left of a flick, rad/s. */
  let glideX = 0;
  let glideY = 0;
  let clock = 0;
  let fill = 0;
  let drawn = 0;
  // Where the root is and how big, as it was when a thumb came down: asked again for every move, the page would be laid out again for every move.
  let w = 1;
  let h = 1;
  let x0 = 0;
  let y0 = 0;

  const calm = (): boolean => !!root.closest("[data-calm]");
  const puts = (key: ThumbKey, on: boolean): void => {
    const el = taps.get(key);
    if (el) el.dataset.at = on ? "on" : "rest";
  };

  const release = (id: number, lifted = true): void => {
    if (left?.id === id) {
      left = null;
      run = false;
      pad.steer = pad.lean = 0;
      foot.x = foot.y = 0;
      pad.active = false;
      stick.dataset.at = "rest";
      delete stick.dataset.run;
      stick.style.transform = nub.style.transform = "";
    }
    if (right === id) {
      right = null;
      pad.crouch = false;
      ring.dataset.at = "rest";
      ring.style.transform = "";
      if (fill > 0.15 && hooks.playing() && !calm()) {
        wave.animate?.([{ transform: "scale(.92)", opacity: 0.3 + 0.6 * fill }, { transform: `scale(${1.2 + 0.7 * fill})`, opacity: 0 }], { duration: 560, easing: "cubic-bezier(.16,.8,.3,1)" });
      }
    }
    const r = hold.find((t) => t.id === id);
    if (!r) return;
    hold = hold.filter((t) => t !== r);
    if (r.key) puts(r.key, false);
    // It was going somewhere when it left the glass: so does the view, for a moment more.
    if (lifted && r.look && clock - r.at < 0.05 && Math.hypot(r.vx, r.vy) > LOOK.flick) {
      const k = thumbLook(w, Math.hypot(r.vx, r.vy));
      const vx = r.vx * k;
      const vy = -r.vy * k * LOOK.steep;
      const most = Math.min(1, LOOK.most / Math.hypot(vx, vy));
      glideX = vx * most;
      glideY = vy * most;
    }
  };

  /** Which key is under a thumb that comes down at x, y: the nearest, if it is near enough. */
  function under(x: number, y: number): ThumbKey | null {
    let best: ThumbKey | null = null;
    let least = NEAR;
    for (const [k, el] of taps) {
      if (k === "act" ? !wordWas : mode !== "foot") continue;
      const bw = el.offsetWidth;
      const bh = el.offsetHeight;
      const r = Math.min(bw, bh) / 2;
      // Each is a round thing, or one that is longer than it is high with round ends.
      const cx = el.offsetLeft + bw / 2;
      const cy = el.offsetTop + bh / 2;
      const d = Math.hypot(Math.max(0, Math.abs(x - cx) - (bw / 2 - r)), Math.max(0, Math.abs(y - cy) - (bh / 2 - r))) - r;
      if (d < least) {
        least = d;
        best = k;
      }
    }
    return best;
  }

  const down = (e: PointerEvent): void => {
    if (e.pointerType === "mouse" || !hooks.playing() || isControl(e.target)) return;
    const box = root.getBoundingClientRect();
    w = box.width;
    h = box.height;
    x0 = box.left;
    y0 = box.top;
    const x = e.clientX - x0;
    const y = e.clientY - y0;
    const lefty = !!root.closest("[data-lefty]");
    const walks = lefty ? x >= w / 2 : x < w / 2;
    const key = under(x, y);
    if (key) {
      hold.push({ id: e.pointerId, key, look: false, x0: x, y0: y, x, y, at: clock, when: e.timeStamp, vx: 0, vy: 0 });
      tapped.add(key);
      puts(key, true);
      glideX = glideY = 0;
    } else if (walks && !left) {
      left = { id: e.pointerId, x, y, nx: x, ny: y };
      pad.active = true;
      run = false;
      stick.dataset.at = "on";
      stick.style.transform = `translate(${x}px,${y}px)`;
      nub.style.transform = "";
    } else if (!walks && mode === "foot") {
      hold.push({ id: e.pointerId, key: null, look: true, x0: x, y0: y, x, y, at: clock, when: e.timeStamp, vx: 0, vy: 0 });
      glideX = glideY = 0;
    } else if (!walks && right === null) {
      right = e.pointerId;
      pad.crouch = true;
      ring.dataset.at = "on";
      // It comes to the thumb, so that it is seen round it and not under it.
      const rx = lefty ? Math.max(62, Math.min(w / 2 - 40, x)) : Math.min(w - 62, Math.max(w / 2 + 40, x));
      const ry = Math.min(h - 62, Math.max(90, y));
      ring.style.transform = `translate(${rx - ring.offsetLeft - ring.offsetWidth / 2}px,${ry - ring.offsetTop - ring.offsetHeight / 2}px)`;
    } else return;
    hooks.onUse();
    try {
      root.setPointerCapture(e.pointerId);
    } catch {
      /* lifted already */
    }
  };

  /** The stick, from where its thumb is. */
  function push(): void {
    if (!left) return;
    const leash = mode === "foot" ? STROLL.leash : STICK.leash;
    const far = Math.hypot(left.nx - left.x, left.ny - left.y);
    if (far > leash) {
      const k = 1 - leash / far;
      left.x += (left.nx - left.x) * k;
      left.y += (left.ny - left.y) * k;
      stick.style.transform = `translate(${left.x}px,${left.y}px)`;
    }
    const dx = left.nx - left.x;
    const dy = left.ny - left.y;
    const room: Room = { left: left.x, right: w - left.x, up: left.y, down: h - left.y };
    if (mode === "foot") {
      const s = stroll(dx, dy, room);
      foot.x = s.x;
      foot.y = s.y;
      if (s.past) run = true;
      else if (Math.hypot(s.x, s.y) < STROLL.stop) run = false;
      if (run) stick.dataset.run = "1";
      else delete stick.dataset.run;
    } else {
      const t = thumb(dx, dy, room);
      pad.steer = t.steer;
      pad.lean = t.lean;
    }
    nub.style.transform = `translate(${dx}px,${dy}px)`;
  }

  const move = (e: PointerEvent): void => {
    const x = e.clientX - x0;
    const y = e.clientY - y0;
    if (left?.id === e.pointerId) {
      left.nx = x;
      left.ny = y;
      push();
      return;
    }
    const r = hold.find((t) => t.id === e.pointerId);
    if (!r) return;
    if (!r.look) {
      if (Math.hypot(x - r.x0, y - r.y0) < SLIDE) return;
      r.look = true;
      r.x = x;
      r.y = y;
      r.at = clock;
      r.when = e.timeStamp;
      return;
    }
    const dx = x - r.x;
    const dy = y - r.y;
    r.x = x;
    r.y = y;
    // Several of these can come in one frame, or none, so each is asked for its own time: the speed is that of the last few hundredths of a second.
    const dt = Math.max(1 / 240, (e.timeStamp - r.when) / 1000);
    const k = 1 - Math.exp(-dt / 0.03);
    r.vx += (dx / dt - r.vx) * k;
    r.vy += (dy / dt - r.vy) * k;
    r.at = clock;
    r.when = e.timeStamp;
    const g = thumbLook(w, Math.hypot(r.vx, r.vy));
    turnX += dx * g;
    turnY -= dy * g * LOOK.steep;
  };

  const up = (e: PointerEvent): void => release(e.pointerId, e.type === "pointerup");

  const rest = (): void => {
    if (left) release(left.id, false);
    if (right !== null) release(right, false);
    for (const r of [...hold]) release(r.id, false);
    tapped.clear();
    letGo(foot);
    turnX = turnY = glideX = glideY = 0;
    fill = 0;
  };

  // While it is played the glass belongs to the thumbs: no loupe, no menu, no pinch. A panel gets it all back.
  const mine = (e: Event): void => {
    if (hooks.playing() && !isControl(e.target)) e.preventDefault();
  };
  const HARD = { passive: false } as const;
  root.addEventListener("pointerdown", down);
  root.addEventListener("pointermove", move);
  root.addEventListener("pointerup", up);
  root.addEventListener("pointercancel", up);
  root.addEventListener("lostpointercapture", up);
  root.addEventListener("touchstart", mine, HARD);
  root.addEventListener("touchmove", mine, HARD);
  root.addEventListener("gesturestart", mine, HARD);
  root.addEventListener("contextmenu", mine);

  return {
    pad,
    state,
    turn(m, first) {
      mode = m;
      layer.dataset.mode = m;
      if (first) return;
      // The left thumb goes on from where it is: that is the middle of the stick now. What the right one held is let go of.
      const l = left;
      rest();
      if (!l) return;
      left = { id: l.id, x: l.nx, y: l.ny, nx: l.nx, ny: l.ny };
      pad.active = true;
      stick.dataset.at = "on";
      stick.style.transform = `translate(${l.nx}px,${l.ny}px)`;
      nub.style.transform = "";
    },
    step(dt) {
      clock += dt;
      fill += ((pad.crouch ? 1 : 0) - fill) * (1 - Math.exp(-(pad.crouch ? FILL : 14) * dt));
      const now = fill > 0.985 ? 1 : fill < 0.01 ? 0 : fill;
      if (Math.abs(now - drawn) > 0.004 || (now !== drawn && (now === 0 || now === 1))) {
        drawn = now;
        arc.style.strokeDashoffset = (1 - now).toFixed(3);
        ring.dataset.full = now === 1 ? "1" : "";
      }

      // ---------- the thing here ----------
      const says = root.dataset.act ?? "";
      if (says !== wordWas) {
        const el = taps.get("act");
        // It leaves with its word on.
        if (says) word.textContent = says;
        if (el) el.dataset.here = says ? "1" : "";
        wordWas = says;
      }

      // ---------- on foot ----------
      for (const k of KEYS) foot[k] = tapped.has(k);
      for (const r of hold) if (r.key) foot[r.key] = true;
      tapped.clear();
      foot.run = run;
      if (glideX || glideY) {
        const e = Math.exp(-dt / LOOK.glide);
        turnX += glideX * LOOK.glide * (1 - e);
        turnY += glideY * LOOK.glide * (1 - e);
        glideX *= e;
        glideY *= e;
        if (Math.hypot(glideX, glideY) < 0.04) glideX = glideY = 0;
      }
      // A thumb that lies still on the view holds it where it is.
      foot.lookX = turnX || (hold.some((r) => r.look) ? HELD : 0);
      foot.lookY = turnY;
      turnX = turnY = 0;
    },
    rest,
    detach() {
      rest();
      root.removeEventListener("pointerdown", down);
      root.removeEventListener("pointermove", move);
      root.removeEventListener("pointerup", up);
      root.removeEventListener("pointercancel", up);
      root.removeEventListener("lostpointercapture", up);
      root.removeEventListener("touchstart", mine);
      root.removeEventListener("touchmove", mine);
      root.removeEventListener("gesturestart", mine);
      root.removeEventListener("contextmenu", mine);
      layer.remove();
    },
  };
}

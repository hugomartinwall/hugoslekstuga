/**
 * Two thumbs on glass.
 *
 * The left one may come down anywhere on its half: the stick is wherever it
 * lands, and comes along when it is pulled too far. The right one holds a
 * ring: hold to crouch, let go to spring. Both are drawn here, as plain page
 * elements under the root, and are all but gone until a thumb is on them.
 *
 * Each thumb is one pointer and keeps it until it is lifted, so a third
 * finger, a palm or a tap on a key in the corner changes nothing.
 */
import type { Controls, TouchPad } from "../types";
import { STICK, thumb, type Room } from "./hands";

export type TouchHooks = { playing(): boolean; onUse(): void };

export type Touch = {
  readonly pad: TouchPad;
  readonly state: Controls;
  step(dt: number): void;
  rest(): void;
  detach(): void;
};

/** As fast as he folds down (TUNE.crouchRate): the arc is full when he is. */
const FILL = 5.5;
const RING = 52;

const PICTURE = `
<div class="dy-stick" data-at="rest"><i class="dy-stick-rim"></i><i class="dy-stick-nub"></i></div>
<div class="dy-ring" data-at="rest"><i class="dy-ring-wave"></i>
<svg viewBox="-60 -60 120 120" aria-hidden="true"><circle class="dy-ring-core" r="40"/><circle class="dy-ring-rim" r="${RING}"/><circle class="dy-ring-arc" r="${RING}" pathLength="1" stroke-dasharray="1" stroke-dashoffset="1" transform="rotate(-90)"/></svg></div>`;

/** Something of the page's own is under the finger: not a thumb, then. */
const isControl = (t: EventTarget | null): boolean => t instanceof Element && t.closest("a,button,input,label,[role=dialog]") !== null;

export function createTouch(root: HTMLElement, hooks: TouchHooks): Touch {
  const pad: TouchPad = { steer: 0, lean: 0, crouch: false, active: false };
  const layer = document.createElement("div");
  layer.className = "dy-thumbs";
  layer.setAttribute("aria-hidden", "true");
  layer.innerHTML = PICTURE;
  root.append(layer);
  const stick = layer.querySelector<HTMLElement>(".dy-stick")!;
  const nub = layer.querySelector<HTMLElement>(".dy-stick-nub")!;
  const ring = layer.querySelector<HTMLElement>(".dy-ring")!;
  const arc = layer.querySelector<SVGCircleElement>(".dy-ring-arc")!;
  const wave = layer.querySelector<HTMLElement>(".dy-ring-wave")!;

  let left: { id: number; x: number; y: number } | null = null;
  let right: number | null = null;
  let fill = 0;
  let drawn = 0;
  // Where the root is and how big, as it was when a thumb came down: asked again for every move, the page would be laid out again for every move.
  let w = 1;
  let h = 1;
  let x0 = 0;
  let y0 = 0;

  const release = (id: number): void => {
    if (left?.id === id) {
      left = null;
      pad.steer = pad.lean = 0;
      pad.active = false;
      stick.dataset.at = "rest";
      stick.style.transform = nub.style.transform = "";
    }
    if (right === id) {
      right = null;
      pad.crouch = false;
      ring.dataset.at = "rest";
      ring.style.transform = "";
      if (fill > 0.15 && hooks.playing() && !root.closest("[data-calm]")) {
        wave.animate?.([{ transform: "scale(.92)", opacity: 0.3 + 0.6 * fill }, { transform: `scale(${1.2 + 0.7 * fill})`, opacity: 0 }], { duration: 560, easing: "cubic-bezier(.16,.8,.3,1)" });
      }
    }
  };

  const down = (e: PointerEvent): void => {
    if (e.pointerType === "mouse" || !hooks.playing() || isControl(e.target)) return;
    const box = root.getBoundingClientRect();
    w = box.width;
    h = box.height;
    x0 = box.left;
    y0 = box.top;
    const x = e.clientX - x0;
    const y = e.clientY - y0;
    if (x < w / 2 && !left) {
      left = { id: e.pointerId, x, y };
      pad.active = true;
      stick.dataset.at = "on";
      stick.style.transform = `translate(${x}px,${y}px)`;
      nub.style.transform = "";
    } else if (x >= w / 2 && right === null) {
      right = e.pointerId;
      pad.crouch = true;
      ring.dataset.at = "on";
      // It comes to the thumb, so that it is seen round it and not under it.
      const rx = Math.min(w - 62, Math.max(w / 2 + 40, x));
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

  const move = (e: PointerEvent): void => {
    if (left?.id !== e.pointerId) return;
    const x = e.clientX - x0;
    const y = e.clientY - y0;
    const far = Math.hypot(x - left.x, y - left.y);
    if (far > STICK.leash) {
      const k = 1 - STICK.leash / far;
      left.x += (x - left.x) * k;
      left.y += (y - left.y) * k;
      stick.style.transform = `translate(${left.x}px,${left.y}px)`;
    }
    const room: Room = { left: left.x, right: w - left.x, up: left.y, down: h - left.y };
    const t = thumb(x - left.x, y - left.y, room);
    pad.steer = t.steer;
    pad.lean = t.lean;
    nub.style.transform = `translate(${x - left.x}px,${y - left.y}px)`;
  };

  const up = (e: PointerEvent): void => release(e.pointerId);

  const rest = (): void => {
    if (left) release(left.id);
    if (right !== null) release(right);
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
    state: pad,
    step(dt) {
      fill += ((pad.crouch ? 1 : 0) - fill) * (1 - Math.exp(-(pad.crouch ? FILL : 14) * dt));
      const now = fill > 0.985 ? 1 : fill < 0.01 ? 0 : fill;
      if (Math.abs(now - drawn) > 0.004 || (now !== drawn && (now === 0 || now === 1))) {
        drawn = now;
        arc.style.strokeDashoffset = (1 - now).toFixed(3);
        ring.dataset.full = now === 1 ? "1" : "";
      }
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

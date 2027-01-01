/**
 * What is in his pocket, and how much the island talks about him: a sum
 * and five small hands under the small map.
 *
 *   const pocket = createPocket(home, { calm, tell });
 *   pocket.happen(event, frame, eye)   each event once
 *   pocket.frame(state, dt)            once a drawn frame
 *
 * When something comes in, the coins fly there from where it was made, and
 * the sum goes up when they land. One line says how much and what for. At
 * sea it is quiet, and nothing of it is there before he has had anything.
 * What somebody has asked him for stands there as well, for as long as he
 * is on it: what it is, how it stands, and how much of the time is left.
 *
 * All that waits here waits on the game's clock. The coins in the air are
 * the browser's own animations, and only for show: the sum does not need
 * them to be right.
 */
import { MONEY, STOKE_LABEL, STOKE_WORDS, kronor } from "../content/copy";
import type { Frame, HudState, RideEvent } from "../types";
import { COIN, SHAKA } from "./glyphs";
import type { Eye } from "./place";

export type PocketHooks = {
  calm(): boolean;
  /** For somebody who hears the screen. */
  tell(words: string): void;
};

export type Pocket = {
  happen(e: RideEvent, f: Frame, eye: Eye): void;
  frame(s: HudState, dt: number): void;
  destroy(): void;
};

/** How long a line stands there, s; how long a coin is in the air, ms. */
const STAY = { gain: 3.1, coins: 1.9, stoke: 4.6, brief: 1.1, gap: 0.24 } as const;
const FLIGHT = 640;
/** The most coins that are in the air for one sum. */
const MOST = 9;

type Line = { kind: "gain" | "coins" | "stoke"; html: string; stay: number; level?: number };

const escape = (s: string): string => s.replace(/&/g, "&amp;").replace(/</g, "&lt;");

export function createPocket(home: HTMLElement, hooks: PocketHooks): Pocket {
  const box = document.createElement("div");
  box.className = "dy-pocket";
  box.setAttribute("aria-hidden", "true");
  box.innerHTML = `<p class="dy-sum"><b>0</b>\u00a0${MONEY.unit}</p><p class="dy-stoke">${SHAKA.repeat(5)}</p><p class="dy-errand" hidden><b></b><span></span><i hidden></i></p><p class="dy-gain"></p>`;
  const air = document.createElement("div");
  air.className = "dy-air";
  air.setAttribute("aria-hidden", "true");
  home.append(box, air);
  const sum = box.children[0] as HTMLElement;
  const figure = sum.children[0] as HTMLElement;
  const hands = [...box.children[1].children] as SVGElement[];
  const errand = box.children[2] as HTMLElement;
  const [what, stands, left] = [...errand.children] as HTMLElement[];
  const line = box.children[3] as HTMLElement;

  let had = false;
  /** What the figure says, and what it is on its way to. */
  let shown = -1;
  let said = "";
  /** In the air and not counted yet. */
  let flying: { sum: number; wait: number }[] = [];
  let level = -1;
  let quiet: boolean | null = null;
  /** What somebody wants, as it was written last, and how much of the time was left, in hundredths. */
  let asked = "";
  let stood = "";
  let rest = -1;
  let away = false;

  // ---------------------------------------------------------------- the line under it
  const queue: Line[] = [];
  let now: Line | null = null;
  let age = 0;
  let gone = 1;
  const lay = (l: Line): void => {
    now = l;
    age = 0;
    line.innerHTML = l.html;
    line.dataset.kind = l.kind;
    line.dataset.at = "";
    void line.offsetWidth;
    line.dataset.at = "in";
    if (l.level !== undefined) wave(l.level);
  };

  // ---------------------------------------------------------------- the hands
  function wave(n: number): void {
    const h = hands[n - 1];
    if (!h || hooks.calm()) return;
    h.animate?.(
      [
        { transform: "scale(.7) rotate(0)", offset: 0 },
        { transform: "scale(1.62) rotate(-16deg)", offset: 0.18 },
        { transform: "scale(1.62) rotate(15deg)", offset: 0.34 },
        { transform: "scale(1.62) rotate(-13deg)", offset: 0.5 },
        { transform: "scale(1.5) rotate(11deg)", offset: 0.66 },
        { transform: "scale(1.2) rotate(-5deg)", offset: 0.82 },
        { transform: "none", offset: 1 },
      ],
      { duration: 1250, easing: "ease-in-out" },
    );
  }

  // ---------------------------------------------------------------- coins in the air
  /** From one place on the page to another, over the top of a bow. */
  function fly(from: readonly [number, number], to: readonly [number, number], n: number, big: number): void {
    for (let i = 0; i < n; i++) {
      const c = document.createElement("i");
      c.className = "dy-coin";
      c.innerHTML = COIN;
      air.append(c);
      if (!c.animate) {
        c.remove();
        continue;
      }
      // Thrown up in a handful: each a little to its own side.
      const side = n > 1 ? (i / (n - 1) - 0.5) * 2 : 0;
      const x0 = from[0] + side * 18;
      const y0 = from[1] - (i % 3) * 7;
      const mx = (x0 + to[0]) / 2 + side * 46 - (to[0] - x0) * 0.16;
      const my = Math.min(y0, to[1]) - 50 - Math.abs(side) * 24 + Math.abs(to[1] - y0) * 0.2;
      const frames: Keyframe[] = [];
      for (let k = 0; k <= 8; k++) {
        const t = k / 8;
        const a = (1 - t) * (1 - t);
        const b = 2 * t * (1 - t);
        const x = a * x0 + b * mx + t * t * to[0];
        const y = a * y0 + b * my + t * t * to[1];
        const size = big + (0.56 - big) * t;
        // It turns over as it goes, and shows its edge.
        const thin = Math.max(0.16, Math.abs(Math.cos(t * Math.PI * 2.5 + i * 0.7)));
        frames.push({ transform: `translate(${x.toFixed(1)}px, ${y.toFixed(1)}px) scale(${(size * (k === 8 ? 1 : thin)).toFixed(3)}, ${size.toFixed(3)})`, opacity: k === 0 ? 0 : 1 });
      }
      const a = c.animate(frames, { duration: FLIGHT + i * 14, delay: i * 46, easing: "cubic-bezier(.36,.02,.58,1)", fill: "both" });
      a.onfinish = () => {
        c.remove();
        if (i % 2 === 0) sum.animate?.([{ transform: "scale(1)" }, { transform: "scale(1.09)", offset: 0.3 }, { transform: "scale(1)" }], { duration: 240, easing: "ease-out" });
      };
      a.oncancel = () => c.remove();
    }
  }
  /** Where the sum stands. It is asked only when something flies there. */
  const purse = (): [number, number] => {
    const r = sum.getBoundingClientRect();
    const o = home.getBoundingClientRect();
    return r.width > 0 ? [r.left - o.left + r.width / 2, r.top - o.top + r.height / 2] : [o.width - 80, 200];
  };
  /** Off the thing itself if one can see it, and otherwise off him. */
  const start = (p: readonly [number, number, number] | null, f: Frame, eye: Eye): [number, number] | null => {
    for (const q of [p, [f.man.pos[0], f.man.pos[1] + 1.2, f.man.pos[2]] as const]) {
      if (!q) continue;
      const s = eye.see(q);
      if (s.inside) return [s.x, s.y];
    }
    return null;
  };
  function comes(worth: number, p: readonly [number, number, number] | null, f: Frame, eye: Eye, n: number): void {
    const from = hooks.calm() ? null : start(p, f, eye);
    if (from) fly(from, purse(), n, n > 1 ? 1.1 : 1);
    flying.push({ sum: worth, wait: from ? (FLIGHT * 0.86) / 1000 : 0 });
  }

  /** Of the coins he is picking up now. */
  let picked = 0;
  let since = 99;

  return {
    happen(e, f, eye) {
      if (e.k === "money") {
        had = true;
        comes(e.sum, null, f, eye, Math.max(3, Math.min(MOST, Math.round(2 + e.sum / 40))));
        queue.push({ kind: "gain", html: `<b>${MONEY.plus(e.sum)}</b><span>${escape(e.for)}</span>`, stay: STAY.gain });
        hooks.tell(MONEY.spoken(e.sum, e.for, e.have));
      } else if (e.k === "coin") {
        had = true;
        comes(e.worth, e.pos, f, eye, 1);
        picked = since < 2.4 && e.run > 1 ? picked + e.worth : e.worth;
        since = 0;
        const html = `<b>${MONEY.plus(picked)}</b>${e.run >= 3 ? `<span>${MONEY.run(e.run)}</span>` : ""}`;
        // The same line goes on: it would be a flicker otherwise.
        if (now?.kind === "coins") {
          line.innerHTML = html;
          line.dataset.at = "in";
          age = 0;
          gone = 0;
        } else {
          const waits = queue.find((l) => l.kind === "coins");
          if (waits) waits.html = html;
          else queue.push({ kind: "coins", html, stay: STAY.coins });
        }
      } else if (e.k === "bought") {
        // The other way: out of his pocket, and over the counter.
        const from = hooks.calm() ? null : start(null, f, eye);
        if (from && e.price > 0) fly(purse(), from, Math.max(3, Math.min(MOST, Math.round(e.price / 300))), 0.8);
      } else if (e.k === "stoke") {
        if (!e.up) return;
        had = true;
        const w = STOKE_WORDS[Math.max(0, Math.min(5, e.level))];
        const waits = queue.findIndex((l) => l.kind === "stoke");
        if (waits >= 0) queue.splice(waits, 1);
        queue.push({ kind: "stoke", html: `<span>${escape(w.says)}</span><b>${escape(w.pays)}</b>`, stay: STAY.stoke, level: e.level });
        hooks.tell(`${w.says} ${w.pays}.`);
      }
    },
    frame(s, dt) {
      since += dt;
      const e = s.errand ?? null;
      had ||= s.money > 0 || s.stoke > 0 || e !== null;
      if (box.hidden === had) box.hidden = !had;
      if (!had) return;

      // ---------- the sum ----------
      for (const c of flying) c.wait -= dt;
      if (flying.length && flying[0].wait <= 0) flying = flying.filter((c) => c.wait > 0);
      const want = s.money - flying.reduce((n, c) => n + c.sum, 0);
      if (shown < 0) shown = want;
      if (shown !== want) {
        // Quick at first, and at least a krona at a time: it ticks and does not glide.
        const by = (want - shown) * (1 - Math.exp(-6.5 * dt));
        shown = Math.abs(want - shown) < 1 ? want : shown + (Math.abs(by) < 1 ? Math.sign(want - shown) : by);
      }
      const text = kronor(Math.max(0, shown));
      if (text !== said) {
        said = text;
        figure.textContent = text;
      }
      sum.toggleAttribute("data-up", Math.round(want) > Math.round(shown) || (flying.length > 0 && since < 0.5));

      // ---------- the hands ----------
      if (s.stoke !== level) {
        level = s.stoke;
        hands.forEach((h, i) => h.toggleAttribute("data-on", i < level));
        box.dataset.level = String(level);
      }

      // ---------- what somebody wants from him ----------
      const wish = e ? e.who + e.line : "";
      if (wish !== asked) {
        asked = wish;
        errand.hidden = !e;
        if (e) {
          what.textContent = e.line;
          errand.style.setProperty("--dye", e.dye);
          errand.dataset.at = "";
          void errand.offsetWidth;
          errand.dataset.at = "in";
          hooks.tell(e.more ? `${e.line}. ${e.more}.` : `${e.line}.`);
        }
      }
      if (e && e.more !== stood) {
        stood = e.more;
        stands.textContent = e.more;
      }
      const share = e && e.hurry !== null ? Math.max(0, Math.min(100, Math.round((1 - e.hurry) * 100))) : -1;
      if (share !== rest) {
        rest = share;
        left.hidden = share < 0;
        left.style.setProperty("--left", (share / 100).toFixed(2));
        left.toggleAttribute("data-late", share < 25);
      }
      // A wave wants all of him.
      if (away !== (s.ride !== null)) {
        away = s.ride !== null;
        errand.toggleAttribute("data-away", away);
      }

      // ---------- the line ----------
      if (now) {
        // It has stepped back for something that is read first (room.ts): nobody has read it yet.
        if (line.dataset.back === undefined) age += dt;
        // Somebody is waiting: it has been read by then.
        if (age > (queue.length ? Math.min(now.stay, STAY.brief + (now.kind === "stoke" ? 1.8 : 0.5)) : now.stay)) {
          now = null;
          gone = 0;
          line.dataset.at = "out";
        }
      } else {
        gone += dt;
        if (queue.length && gone > STAY.gap) {
          // What people say is not said into the noise of a wave.
          const i = queue.findIndex((l) => l.kind !== "stoke" || !s.ride);
          if (i >= 0) lay(queue.splice(i, 1)[0]);
        }
      }

      const hush = s.mode === "surf" && !now;
      if (hush !== quiet) {
        quiet = hush;
        box.toggleAttribute("data-quiet", hush);
      }
    },
    destroy() {
      box.remove();
      air.remove();
    },
  };
}

/** The hands for somebody who hears the page: the phone says it. */
export { STOKE_LABEL };

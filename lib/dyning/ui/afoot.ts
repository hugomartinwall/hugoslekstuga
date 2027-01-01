/**
 * The words of his life on land: what the action key does here, the tag on
 * a thing in the shop, a route from its post to its bell, what somebody
 * says to him, and what his body has just strung together.
 *
 *   const afoot = createAfoot(home, hooks);
 *   afoot.land(land)                      the island, once it is there: where the posts and the people are
 *   afoot.know(life)                      his board and his times: when they change
 *   afoot.happen(event, frame, eye)       each event once, in their order
 *   afoot.frame(state, frame, eye, busy, at)  once a drawn frame; `busy`: the lower left is taken; `at`: where the thing
 *                                         is that the prompt is about, if anybody knows
 *
 * One thing at a time stands in the middle low, and it is the one that a
 * key does something about. Everything that belongs to a thing in the world
 * stands beside that thing, and moves with it. Under two thumbs the action
 * key has its own word on it (input/touch.ts), so there is no line then.
 */
import { boardOf, MEASURES } from "../content/boards";
import { FLOW, FLOW_WORD, MEDAL_WORD, ROUTE, TAG, clockText, kronor, promptWords, type HintHands } from "../content/copy";
import { CAST } from "../content/feed";
import { medalsOf } from "../content/routes";
import { itemById } from "../content/wardrobe";
import { keyFor, mark } from "../input/marks";
import type { Land, Route } from "../land/format";
import type { Frame, HudState, Life, Medal, Move, RideEvent, V3, Ware } from "../types";
import { COIN, spell } from "./glyphs";
import { medal } from "./medal";
import type { Eye } from "./place";
import { foot, tie, type Rect, type Room } from "./room";

export type AfootHooks = {
  calm(): boolean;
  hands(): HintHands;
  /** What is free on the page, and where. */
  room(): Pick<Room, "free" | "along" | "rings">;
  /** What stands on the thumb's own key, or nothing. */
  act(words: string | null): void;
  /** The thumbs' key for a route once more was pressed. */
  again(): void;
  /** For somebody who hears the screen. */
  tell(words: string, first?: boolean): void;
};

export type Afoot = {
  land(l: Land | null): void;
  know(life: Life): void;
  happen(e: RideEvent, f: Frame, eye: Eye): void;
  frame(s: HudState, f: Frame, eye: Eye, busy: boolean, at: V3 | null): void;
  /** Somebody speaks. */
  readonly talks: boolean;
  /** Something in the middle low: no lesson there now. */
  readonly asks: boolean;
  /** The post of a route has the lower left. */
  readonly post: boolean;
  /** Where the tag hangs and where a line stands, as long as they go with something in the world. */
  readonly tag: Rect | null;
  readonly line: Rect | null;
  /** The route he is near or on, by its id: for the card at the bell. */
  route(id: string): Route | null;
  destroy(): void;
};

const NEAR = {
  /** How near a post one can read it, m, and how far away it is let go again. */
  post: 4.6,
  leave: 6,
  /** A gate nearer than this needs no mark any more, m. */
  gate: 2.2,
  /** Somebody further away than this is heard and not seen: the words stand below. */
  voice: 26,
} as const;
/** A prompt that is gone for less than this was not gone, s. */
const BLINK = 0.14;
/** A page narrower than this has no room beside anything, px. */
const NARROW = 720;
const LOW = 520;

const escape = (s: string): string => s.replace(/&/g, "&amp;").replace(/</g, "&lt;");
const MEDALS: readonly Medal[] = ["gold", "silver", "bronze"];

const PAGE = `
<div class="dy-run" aria-hidden="true"><b></b><p><span class="dy-run-gate"></span><span class="dy-run-coins">${COIN}<i></i></span></p></div>
<button type="button" class="dy-again">${mark("again")}</button>
<div class="dy-gate" aria-hidden="true"><i></i><svg viewBox="0 0 24 24"><path d="M8 4.500 16.500 12 8 19.500"/></svg><span></span></div>
<ol class="dy-flow" aria-hidden="true"><li></li><li></li><li></li><li class="dy-flow-count"></li></ol>
<div class="dy-post" aria-hidden="true"></div>
<svg class="dy-string" aria-hidden="true"><path/></svg>
<div class="dy-tag" aria-hidden="true"></div>
<p class="dy-line" aria-hidden="true"></p>
<p class="dy-do" aria-hidden="true"></p>`;

export function createAfoot(home: HTMLElement, hooks: AfootHooks): Afoot {
  const holder = document.createElement("div");
  holder.className = "dy-afoot";
  holder.innerHTML = PAGE;
  home.append(holder);
  const get = <T extends Element = HTMLElement>(q: string): T => holder.querySelector<T>(q)!;
  const ask = get(".dy-do");
  const tag = get(".dy-tag");
  const string = get<SVGSVGElement>(".dy-string");
  const twine = get<SVGPathElement>(".dy-string path");
  const run = get(".dy-run");
  const clock = get(".dy-run > b");
  const gateWord = get(".dy-run-gate");
  const coinBox = get(".dy-run-coins");
  const coinWord = get(".dy-run-coins i");
  const again = get<HTMLButtonElement>(".dy-again");
  const gate = get(".dy-gate");
  const ring = get(".dy-gate > i");
  const arrow = get<SVGSVGElement>(".dy-gate > svg");
  const gateFar = get(".dy-gate > span");
  const post = get(".dy-post");
  const flow = get(".dy-flow");
  const flowRows = [...flow.children].slice(0, 3) as HTMLElement[];
  const flowCount = flow.children[3] as HTMLElement;
  const line = get(".dy-line");

  let land: Land | null = null;
  let life: Life | null = null;

  /** In, out, and not said twice. */
  const lit = new Map<Element, boolean>();
  const light = (el: HTMLElement | SVGElement, on: boolean): void => {
    if ((lit.get(el) ?? false) === on) return;
    lit.set(el, on);
    el.dataset.at = on ? "in" : "out";
  };
  const put = (el: HTMLElement, x: number, y: number): void => {
    el.style.transform = `translate(${x.toFixed(1)}px, ${y.toFixed(1)}px)`;
  };

  // ---------------------------------------------------------------- the action key
  let asked = "";
  let askedHands = "";
  let missing = 0;
  let asking = false;
  /** It is on the thumb's key, and nothing else speaks of it. */
  let quiet = false;
  /** It was something that he does for somebody, and not talk. */
  let deed = false;

  function prompt(s: HudState, day: number, dt: number): void {
    const p = s.prompt;
    const hands = hooks.hands();
    if (p) {
      const words = promptWords(p, s.ware, day);
      missing = 0;
      const hush = !!p.quiet;
      if (words.line !== asked || hands !== askedHands || hush !== quiet) {
        // Where he could only talk he can now give something back, say: whoever does not see the key hears of that as well.
        const news = !asking || quiet || hands !== askedHands || (p.key === "do" && !deed);
        deed = p.key === "do";
        quiet = hush;
        asked = words.line;
        askedHands = hands;
        if (!quiet) {
          // It comes in as the first of them and changes in place after that: nothing flickers while he walks along a row of boards.
          ask.innerHTML = `<span>${spell(`${keyFor("act", hands)} ${words.line}`, hands === "pad")}</span>`;
          // What a sign says is read where its key stands, and the key steps back for as long (dyning.css).
          ask.toggleAttribute("data-read", p.key === "read");
          if (news) hooks.tell(`${hands === "keys" ? "E" : hands === "pad" ? "X" : "The key"}: ${words.line}.`);
        }
        hooks.act(words.short);
      }
      asking = true;
    } else if (asking) {
      missing += dt;
      if (missing < BLINK) return;
      asking = quiet = false;
      asked = "";
      hooks.act(null);
    }
    light(ask, asking && !quiet && hands !== "touch");
  }

  // ---------------------------------------------------------------- the tag on a thing in the shop
  let tagged = "";
  let tagAt: V3 | null = null;
  let tagSide = 1;
  let tagW = 0;
  let tagH = 0;
  let tx = 0;
  let ty = 0;
  let tagOn = false;
  /** Where it hangs, or is on its way to. */
  const hung: Rect = { x: 0, y: 0, w: 0, h: 0 };
  let hangs = false;

  function tagHtml(w: Ware, money: number): { html: string; spoken: string } {
    const short = Math.max(0, w.price - money);
    const state = w.using ? (w.kind === "board" ? TAG.riding : TAG.wearing) : w.owned ? TAG.yours : short > 0 ? TAG.missing(short) : "";
    const foot = state ? `<p class="dy-tag-state"${!w.owned && short > 0 ? " data-short" : ""}>${state}</p>` : "";
    const price = w.owned ? "" : `<p class="dy-tag-price">${kronor(w.price)}\u00a0<small>kr</small></p>`;
    if (w.kind === "wear") {
      const it = itemById(w.id);
      const name = it?.name ?? "";
      return { html: `<i class="dy-tag-hole"></i><h3>${escape(name)}</h3>${price}<p class="dy-tag-line">${escape(it?.line ?? "")}</p>${foot}`, spoken: TAG.spoken(name, it?.line ?? "", w, short) };
    }
    const b = boardOf(w.id);
    const his = life && life.board !== b.id ? boardOf(life.board) : null;
    const bars = MEASURES.map(
      (m) => `<div><dt>${m.name}</dt><dd${his ? " data-his" : ""} style="--v:${b[m.key] / 10}${his ? `;--his:${his[m.key] / 10}` : ""}"></dd></div>`,
    ).join("");
    return {
      html: `<i class="dy-tag-hole"></i><h3>${escape(b.name)}</h3>${price}<p class="dy-tag-line">${escape(b.line)}</p><dl class="dy-bars">${bars}</dl>${his ? `<p class="dy-tag-now">${TAG.now(his.name)}</p>` : ""}${foot}`,
      spoken: TAG.spoken(b.name, b.line, w, short),
    };
  }
  /** Where the thing is, if nobody says: the nearest of its kind that has its name. */
  function wareAt(w: Ware, f: Frame): V3 | null {
    let best: V3 | null = null;
    let near = 5;
    for (const s of land?.spots ?? []) {
      if (s.k !== w.kind || s.note !== w.id) continue;
      const d = Math.hypot(s.p[0] - f.man.pos[0], s.p[2] - f.man.pos[2]);
      if (d < near) {
        near = d;
        best = s.p;
      }
    }
    return best;
  }
  function ware(s: HudState, f: Frame, eye: Eye, dt: number, place: V3 | null): void {
    const w = s.ware;
    const key = w ? `${w.kind} ${w.id} ${w.owned} ${w.using} ${w.price} ${w.owned ? 0 : Math.max(0, w.price - s.money)} ${life?.board}` : "";
    if (w && key !== tagged) {
      const { html, spoken } = tagHtml(w, s.money);
      const another = !tagged.startsWith(`${w.kind} ${w.id} `);
      tag.innerHTML = html;
      tag.dataset.kind = w.kind;
      tagW = tag.offsetWidth;
      tagH = tag.offsetHeight;
      if (another) {
        hooks.tell(spoken);
        // Another board, another tag: it comes from its own board and does not slide over from the last one.
        lit.set(tag, false);
        delete tag.dataset.at;
        void tag.offsetWidth;
        tagOn = false;
      }
    }
    if (w) tagged = key;
    hangs = false;
    if (!w) {
      if (tagOn) light(tag, false);
      string.toggleAttribute("data-on", false);
      tagOn = false;
      tagged = "";
      return;
    }
    tagAt = place ?? wareAt(w, f);
    const fixed = eye.w < NARROW || eye.h < LOW || !tagAt;
    tag.toggleAttribute("data-fixed", fixed);
    if (fixed || !tagAt) {
      tag.style.transform = "";
      string.toggleAttribute("data-on", false);
      tagOn = true;
      light(tag, true);
      return;
    }
    // Tied round it at the height of his chest, whatever the spot itself is: the floor under a board, or the hook of a hat.
    const low = tagAt[1] - f.man.pos[1] < 0.6;
    const at: V3 = [tagAt[0], tagAt[1] + (w.kind === "board" ? Math.min(1.5, boardOf(w.id).size.long * 0.66) : low ? 1.35 : 0.05), tagAt[2]];
    const p = eye.see(at);
    const half = (eye.px * (w.kind === "board" ? 0.3 : 0.24)) / Math.max(0.6, p.far);
    // It ends over the line of the key; and where people speak at the foot of the page, over that.
    const under = hooks.hands() === "touch" ? 96 : foot(eye.w, eye.h);
    hung.y = Math.max(24, Math.min(eye.h - tagH - under, p.y - tagH * 0.32));
    const { from, to } = hooks.room().free(hung.y, tagH);
    ({ x: hung.x, side: tagSide } = tie(p.x, half, tagW, from, to, tagOn ? tagSide : 0));
    hung.w = tagW;
    hung.h = tagH;
    hangs = true;
    // It swings there, and where nobody sees it (room.ts) it is there at once.
    const k = tagOn && tag.dataset.back === undefined ? 1 - Math.exp(-13 * dt) : 1;
    tx += (hung.x - tx) * k;
    ty += (hung.y - ty) * k;
    put(tag, tx, ty);
    tag.dataset.side = tagSide > 0 ? "right" : "left";
    // The string: from the hole in the tag to the thing, and it hangs.
    const hx = tagSide > 0 ? tx + 15 : tx + tagW - 15;
    const hy = ty + 17;
    const ex = p.x + (tagSide > 0 ? half * 0.55 : -half * 0.55);
    const ey = p.y - 6;
    const sag = 10 + Math.abs(hx - ex) * 0.16;
    twine.setAttribute("d", `M${hx.toFixed(1)} ${hy.toFixed(1)}Q${((hx + ex) / 2).toFixed(1)} ${(Math.max(hy, ey) + sag).toFixed(1)} ${ex.toFixed(1)} ${ey.toFixed(1)}`);
    string.toggleAttribute("data-on", p.ahead);
    tagOn = true;
    light(tag, p.ahead);
  }

  // ---------------------------------------------------------------- a route
  let beside: Route | null = null;
  let posted = "";
  let clockWas = "";
  let gateWas = "";
  let coinWas = -1;
  let farWas = "";
  const byId = (id: string): Route | null => land?.routes.find((r) => r.id === id) ?? null;

  function postHtml(r: Route): string {
    const m = medalsOf(r);
    const mine = life?.routes[r.id];
    const dots = Array.from({ length: 5 }, (_, i) => `<i${i < r.grade ? " data-on" : ""}></i>`).join("");
    const best = mine && mine.best > 0 ? `<p class="dy-post-best">${ROUTE.best(mine.best, mine.medal)}</p>` : "";
    return `<p class="dy-name"><span>${escape(r.name)}</span></p><i class="dy-hair"></i><p class="dy-name-line">${escape(r.about)}</p><p class="dy-grade">${dots}<span>${ROUTE.grade[r.grade] ?? ""}</span></p><ol class="dy-times">${MEDALS.map((k) => `<li><canvas></canvas><b>${clockText(m[k])}</b></li>`).join("")}</ol>${best}`;
  }
  function posts(s: HudState, f: Frame, busy: boolean): void {
    const [x, y, z] = f.man.pos;
    let near: Route | null = null;
    if (land && s.mode === "foot" && !s.route && !busy) {
      let best = Infinity;
      for (const r of land.routes) {
        const d = Math.hypot(r.start[0] - x, r.start[2] - z);
        if (d < (r === beside ? NEAR.leave : NEAR.post) && Math.abs(r.start[1] - y) < 2.5 && d < best) {
          best = d;
          near = r;
        }
      }
    }
    beside = near;
    if (near) {
      const mine = life?.routes[near.id];
      const key = `${near.id} ${mine?.best ?? 0}`;
      if (key !== posted) {
        posted = key;
        post.innerHTML = postHtml(near);
        post.querySelectorAll("canvas").forEach((c, i) => c.replaceWith(medal(MEDALS[i], 88)));
        delete post.dataset.at;
        lit.set(post, false);
        void post.offsetWidth;
        const m = medalsOf(near);
        hooks.tell(`${near.name}. ${near.about} ${ROUTE.gradeSpoken(near.grade)} ${MEDALS.map((k) => `${MEDAL_WORD[k]} ${clockText(m[k])}`).join(", ")}.`);
      }
    }
    light(post, near !== null);
    if (!near && posted && lit.get(post) === false) posted = "";
  }
  function running(s: HudState, f: Frame, eye: Eye): void {
    const r = s.route;
    light(run, r !== null);
    if (!r) {
      light(gate, false);
      return;
    }
    const t = clockText(r.seconds);
    if (t !== clockWas) clock.textContent = clockWas = t;
    const g = ROUTE.gate(r.gate, r.gates);
    if (g !== gateWas) gateWord.textContent = gateWas = g;
    if (r.coins !== coinWas) {
      coinWas = r.coins;
      coinWord.textContent = String(r.coins);
      coinBox.hidden = r.of === 0;
    }
    if (!r.next) {
      light(gate, false);
      return;
    }
    const [mx, my, mz] = f.man.pos;
    const far = Math.hypot(r.next[0] - mx, r.next[1] - my - 0.9, r.next[2] - mz);
    const at = eye.see(r.next);
    const margin = eye.w < NARROW ? 34 : 56;
    const box = { left: margin, right: margin, top: margin + 8, bottom: margin + (hooks.hands() === "touch" ? 150 : 20) };
    const shown = at.ahead && at.x > box.left && at.x < eye.w - box.right && at.y > box.top && at.y < eye.h - box.bottom;
    light(gate, far > NEAR.gate);
    gate.toggleAttribute("data-rim", !shown);
    if (shown) {
      // As large as the gate itself is from here: one runs through it, not at it.
      const radius = byId(r.id)?.gates[r.gate]?.[3] ?? 1.4;
      const size = Math.max(26, Math.min(eye.h * 0.5, (2 * radius * eye.px) / Math.max(1, at.far)));
      put(gate, at.x, at.y);
      ring.style.width = ring.style.height = `${size.toFixed(1)}px`;
      gate.style.opacity = "";
      gateFar.style.transform = `translate(-50%, ${(size / 2 + 6).toFixed(1)}px)`;
      // It has to be round that gate, whatever is written there.
      gate.toggleAttribute("data-over", hooks.room().rings(at.x, at.y, size / 2));
    } else {
      const e = eye.rim(at, box);
      const { x, y } = hooks.room().along(e.x, e.y, eye.h - box.bottom);
      put(gate, x, y);
      arrow.style.transform = `rotate(${((e.turn * 180) / Math.PI).toFixed(1)}deg)`;
      gateFar.style.transform = "translate(-50%, 22px)";
    }
    const m = far < 12 ? "" : `${Math.round(far / 5) * 5} m`;
    if (m !== farWas) gateFar.textContent = farWas = m;
  }

  // ---------------------------------------------------------------- once more
  let againWas = "";
  // While the other thumb is on its stick a phone sends no click: so the finger that comes down is the press. The click
  // that may follow it finds nothing left to do.
  const touched = (e: PointerEvent): void => {
    if (e.pointerType !== "mouse") hooks.again();
  };
  const pressed = (): void => hooks.again();
  again.addEventListener("pointerdown", touched);
  again.addEventListener("click", pressed);
  /** There for as long as it would do something. Only thumbs have it on the glass (dyning.css): the others have a key for it. */
  function once(s: HudState): void {
    if (s.again !== null && s.again !== againWas) again.setAttribute("aria-label", ROUTE.againKey((againWas = s.again)));
    light(again, s.again !== null);
  }

  // ---------------------------------------------------------------- one move into the next
  let moveWas: Move | null = null;
  let newest = 0;
  let sinceFlow = 99;
  let flowOn = false;
  let countWas = 0;
  /** The names of the last few, for the moment when there are three of them. */
  let strung: string[] = [];

  function hang(word: string): void {
    newest = (newest + 1) % flowRows.length;
    flowRows.forEach((r, i) => {
      const slot = (newest - i + flowRows.length) % flowRows.length;
      if (slot > 0 && r.dataset.slot !== undefined && r.dataset.slot !== "off") r.dataset.slot = String(slot);
    });
    const row = flowRows[newest];
    row.textContent = word;
    delete row.dataset.slot;
    void row.offsetWidth;
    row.dataset.slot = "0";
  }
  function flows(s: HudState, f: Frame, dt: number): void {
    const { move } = f.man.pose;
    if (s.flow <= 0 && strung.length) strung = [];
    if (move !== moveWas) {
      moveWas = move;
      const word = FLOW_WORD[move];
      if (word && s.mode === "foot") {
        strung = [...strung.slice(-2), word];
        if (flowOn) hang(word);
      }
    }
    if (s.flow >= FLOW.from && s.flow !== countWas) {
      sinceFlow = 0;
      flowCount.textContent = FLOW.count(s.flow);
      if (!flowOn) {
        flowOn = true;
        for (const r of flowRows) delete r.dataset.slot;
        for (const w of strung) hang(w);
      }
      if (!hooks.calm()) flowCount.animate?.([{ transform: "scale(1)" }, { transform: "scale(1.14)", offset: 0.3 }, { transform: "scale(1)" }], { duration: 320, easing: "ease-out" });
    }
    countWas = s.flow;
    sinceFlow += dt;
    if (flowOn && (s.flow < FLOW.from ? sinceFlow > 0.9 : sinceFlow > 3.4)) flowOn = false;
    light(flow, flowOn);
  }

  // ---------------------------------------------------------------- what somebody says
  let speaker: V3 | null = null;
  let lineFor = 0;
  let lineW = 0;
  let lineH = 0;
  let lx = 0;
  let ly = 0;
  let lineSet = false;
  /** Where it stands over somebody's head, or is on its way to. */
  const over: Rect = { x: 0, y: 0, w: 0, h: 0 };
  /** The one he turned to a moment ago: what is said next is said by them. */
  let turned: { p: V3; what: string } | null = null;

  const dyeOf = (who: string): string | null => Object.values(CAST).find((c) => c.name === who || c.name.startsWith(`${who},`) || c.name.startsWith(`${who} `))?.dye ?? null;
  function says(e: Extract<RideEvent, { k: "say" }>): void {
    const from = turned?.p ?? land?.spots.find((q) => (q.k === "sell" || q.k === "talk") && !!e.who && q.note === e.who)?.p ?? null;
    // A sign says it itself, and it can be read there; what is written below is for whoever stands behind it.
    speaker = turned?.what === "sign" ? null : from;
    turned = null;
    const dye = dyeOf(e.who);
    line.innerHTML = `${e.who ? `<b${dye ? ` style="--dye:${dye}"` : ""}>${escape(e.who)}</b>` : ""}<span>${escape(e.text)}</span>`;
    line.toggleAttribute("data-sign", !e.who && !speaker);
    lineFor = e.seconds;
    // Measured as it will stand over somebody's head; at the foot of the page it needs no measure.
    line.toggleAttribute("data-there", speaker !== null);
    lineW = line.offsetWidth;
    lineH = line.offsetHeight;
    lineSet = false;
    lit.set(line, false);
    delete line.dataset.at;
    void line.offsetWidth;
    hooks.tell(e.who ? `${e.who}: ${e.text}` : e.text, true);
  }
  function talking(f: Frame, eye: Eye, dt: number): void {
    if (lineFor > 0) lineFor -= dt;
    const on = lineFor > 0;
    if (on && speaker) {
      const at = eye.see([speaker[0], speaker[1] + 2.15, speaker[2]]);
      const seen = at.ahead && at.far < NEAR.voice && at.x > 30 && at.x < eye.w - 30 && at.y > 40 && at.y < eye.h * 0.8 && eye.w >= NARROW;
      line.toggleAttribute("data-there", seen);
      if (seen) {
        over.y = Math.max(16, at.y - lineH);
        // Beside his money and a clock that runs, and not across them, whoever it is that stands behind those.
        const { from, to } = hooks.room().free(over.y, lineH);
        over.x = Math.max(from, Math.min(to - lineW, at.x - lineW / 2));
        over.w = lineW;
        over.h = lineH;
        const k = lineSet ? 1 - Math.exp(-14 * dt) : 1;
        lx += (over.x - lx) * k;
        ly += (over.y - ly) * k;
        lineSet = true;
        put(line, lx, ly);
      } else {
        line.style.transform = "";
        lineSet = false;
      }
    } else if (!speaker) {
      line.toggleAttribute("data-there", false);
      line.style.transform = "";
    }
    light(line, on);
  }

  return {
    land(l) {
      land = l;
    },
    know(l) {
      life = l;
    },
    happen(e, f) {
      if (e.k === "use") turned = e.what === "talk" || e.what === "sign" ? { p: e.pos, what: e.what } : null;
      else if (e.k === "say") says(e);
      else if (e.k === "mode") turned = null;
      else if (e.k === "route" && e.did === "start") {
        // Struck while he runs, and not at the moment he gets it.
        for (const m of MEDALS) window.setTimeout(() => medal(m, 8), 400 + MEDALS.indexOf(m) * 350);
        clockWas = gateWas = "";
        coinWas = -1;
        void f;
      } else if (e.k === "route" && e.did === "gate" && !hooks.calm()) {
        gateWord.animate?.([{ transform: "scale(1)" }, { transform: "scale(1.18)", offset: 0.25 }, { transform: "scale(1)" }], { duration: 360, easing: "ease-out" });
      }
    },
    frame(s, f, eye, busy, at) {
      const { dt } = f;
      prompt(s, f.day, dt);
      ware(s, f, eye, dt, at);
      posts(s, f, busy);
      running(s, f, eye);
      once(s);
      flows(s, f, dt);
      talking(f, eye, dt);
      holder.toggleAttribute("data-line", lineFor > 0);
    },
    get talks() {
      return lineFor > 0;
    },
    get asks() {
      return asking && !quiet && hooks.hands() !== "touch";
    },
    get post() {
      return beside !== null;
    },
    get tag() {
      return hangs ? hung : null;
    },
    get line() {
      return lineSet ? over : null;
    },
    route: byId,
    destroy() {
      hooks.act(null);
      again.removeEventListener("pointerdown", touched);
      again.removeEventListener("click", pressed);
      holder.remove();
    },
  };
}

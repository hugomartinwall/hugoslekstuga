/**
 * The words on the water, and on land.
 *
 *   const hud = createHud(root, { onMap });
 *   hud.sea(world)            what the small map is of, once it is there
 *   hud.land(land)            the island with all that stands on it, once that is there
 *   hud.town(town)            the same from straight above, for the small map (town.ts), when it has been worked out
 *   hud.know(save, life)      what has been seen and found, and what is his: when it changes
 *   hud.frame(state, frame)   once a drawn frame; what there was room for in it is for the rules (`GameState.page`)
 *   hud.photo(print)          right after the frame that ended a ride, if somebody took a picture of it
 *   hud.snap(print, name)     he has had his picture taken before a view, and that is what the view is called
 *   hud.say(word)             a word in the corner: something was switched with a key that has no button here
 *   hud.show(on)              gone behind a panel, and before the picture
 *   hud.destroy()
 *
 * Plain page elements, made once. A frame only writes what has changed: a
 * few transforms, a figure when it ticks. Everything that comes and goes
 * by itself (a name, a result, a trick) is timed on the game's own clock,
 * so it waits when the game does.
 *
 * The top left is one place for one number: how big the next wave is and
 * when, or, once somebody is on it, what the ride is worth. The lower left
 * is where a film puts its titles. The top right is the small map
 * (minimap.ts), which is also the one button there is (thumbs have one more
 * while they run a route), and under it is what he has in his pocket
 * (pocket.ts). The middle belongs to the surfer, and when he walks, to
 * whatever he stands before (afoot.ts).
 */
import { BREAKS } from "../content/breaks";
import { boardOf } from "../content/boards";
import { ASHORE, BOUGHT, CORNER, FLOATS, HINTS, INCOMING, INSIDE, MEDAL_WORD, PICTURE as PHOTO, ROUTE, SNAP, TRICK_WORD, bestWord, clockText, metresText, mirrored, rideFacts, rideLine, rideSpoken, routeLine, scoreText, type HintHands, type HintKey } from "../content/copy";
import { HOME_AT } from "../content/feed";
import { PLACES } from "../content/places";
import { medalsOf } from "../content/routes";
import type { Land, Route } from "../land/format";
import type { World } from "../sea/field";
import type { BoardId, DyningSave, Frame, HudState, Life, Medal, Page, RideEvent, V3 } from "../types";
import { createAfoot } from "./afoot";
import { ICON, keyLegend, spell } from "./glyphs";
import { medal } from "./medal";
import { createMiniMap, type Mark } from "./minimap";
import { createEye } from "./place";
import { createPocket } from "./pocket";
import { createRoom } from "./room";
import { onTap } from "./tap";
import type { Town } from "./town";

export type HudHooks = {
  onMap(): void;
  /** The thumbs' key for a route once more. */
  onAgain?(): void;
  /** Where the thing is that `HudState.prompt` is about, in the world (`DyningHandle.promptAt`). */
  at?(): V3 | null;
};

export type Hud = {
  sea(world: World): void;
  land(land: Land | null): void;
  town(town: Town | null): void;
  know(save: DyningSave, life?: Life): void;
  frame(s: HudState, f: Frame): Page;
  photo(print: HTMLCanvasElement): void;
  snap(print: HTMLCanvasElement, name: string): void;
  say(word: string): void;
  show(on: boolean): void;
  destroy(): void;
};

/** How long each stands there, s. */
const STAY = { trick: 2.7, card: 6.4, best: 8, photo: 8.5, first: 5, again: 2.8, float: 3.6, wait: 12, leave: 0.55, read: 3.2, bell: 8.5, note: 5, blink: 2 } as const;
/** The most tricks that hang in the air at once. */
const ROWS = 4;
/** The tallest wave the scale has room for, m. */
const TALLEST = 15;
/** Waves come this far apart, s: the arc is empty one wave ahead and full when it is here. */
const PERIOD = 13;

type Low = {
  kind: "result" | "name" | "float" | "bell" | "note" | "snap";
  html: string;
  spoken: string;
  stay: number;
  print?: HTMLCanvasElement;
  /** What stands under the picture, on its own paper. */
  under?: string;
  /** Struck, and not markup: put where the card has a place for it. */
  medal?: Medal;
};
/** News comes before names. */
const NEWS: ReadonlySet<Low["kind"]> = new Set(["result", "bell", "snap"]);
/** These are about a run that is over. */
const ROUTES: ReadonlySet<Low["kind"]> = new Set(["bell", "note"]);

const escape = (s: string): string => s.replace(/&/g, "&amp;").replace(/</g, "&lt;");

const PICTURE = `
<div class="dy-veil"></div>
<div class="dy-shade" data-of="now"></div><div class="dy-shade" data-of="low"></div><div class="dy-shade" data-of="hint"></div>
<div class="dy-now" aria-hidden="true">
<div class="dy-cue"><svg viewBox="-20 -20 40 40"><circle r="17.5"/><circle class="dy-cue-arc" r="17.5" pathLength="1" stroke-dasharray="1" stroke-dashoffset="1" transform="rotate(-90)"/></svg><span class="dy-cue-size"></span><span class="dy-cue-when"></span></div>
<div class="dy-live"><span class="dy-gauge"><i></i><b></b></span><span class="dy-score">0.00</span><ol class="dy-chain">${`<li><span></span><b></b></li>`.repeat(ROWS)}</ol></div>
</div>
<div class="dy-tube" aria-hidden="true"><span class="dy-tube-time"></span><span class="dy-tube-word">${INSIDE}</span></div>
<div class="dy-low" aria-hidden="true"></div>
<div class="dy-print" aria-hidden="true"><div class="dy-paper"></div></div>
<p class="dy-hint" aria-hidden="true"></p>
<button type="button" class="dy-mini" aria-label="${CORNER.map}"><i class="dy-mini-grip">${ICON.pause}</i><span class="dy-mini-word" aria-hidden="true">${CORNER.map}${keyLegend("M", false)}</span></button>
<p class="dy-said" aria-live="polite"></p>
<p class="dy-sr" role="status"></p>
<p class="dy-sr" data-of="life" aria-live="polite"></p>`;

/** The name of a wave or a place, as a film writes where we are. */
function nameCard(id: string, name: string, first: boolean, land: Land | null): Low {
  const wave = BREAKS.find((b) => b.id === id);
  const spot = PLACES.find((p) => p.id === id) ?? land?.named.find((p) => p.id === id);
  const gloss = wave ? `${wave.gloss[0].toUpperCase()}${wave.gloss.slice(1)}.` : "";
  const line = [gloss, first ? (wave?.line ?? spot?.line ?? "") : ""].filter(Boolean).join(" ");
  return {
    kind: "name",
    html: `<p class="dy-name"><span>${escape(name)}</span></p><i class="dy-hair"></i>${line ? `<p class="dy-name-line">${escape(line)}</p>` : ""}`,
    spoken: `${name}. ${line}`,
    stay: first ? STAY.first : STAY.again,
  };
}

function floatCard(found: number, total: number, first: boolean): Low {
  const dots = Array.from({ length: total }, (_, i) => `<i${i < found ? ` data-on${i === found - 1 ? ` data-new` : ""}` : ""}></i>`).join("");
  const line = found >= total ? FLOATS.all : first ? FLOATS.first : "";
  return {
    kind: "float",
    html: `<p class="dy-float">${FLOATS.name}<span>${FLOATS.count(found, total)}</span></p><p class="dy-dots">${dots}</p>${line ? `<p class="dy-name-line">${escape(line)}</p>` : ""}`,
    spoken: `${FLOATS.name}, ${FLOATS.count(found, total)}. ${line}`,
    stay: found >= total ? STAY.first + 2 : line ? STAY.first : STAY.float,
  };
}

function resultCard(e: Extract<RideEvent, { k: "ride-over" }>): Low {
  const r = e.ride;
  const best = bestWord(r.best);
  const facts = rideFacts(r)
    .map((f) => `<li><b>${escape(f.figure)}</b>${f.of ? ` ${escape(f.of)}` : ""}</li>`)
    .join("");
  return {
    kind: "result",
    html: `${best ? `<p class="dy-best">${best}</p>` : ""}<p class="dy-result"><span>${scoreText(r.score)}</span></p><p class="dy-result-line">${escape(rideLine(r))}</p><ul class="dy-facts">${facts}</ul>`,
    spoken: rideSpoken(r, best),
    stay: best ? STAY.best : STAY.card,
  };
}

/** Whose key for once more stands on the two that follow. Null: nobody's, for it would do something else. */
type Once = HintHands | null;
const once = (hands: HintHands): string => spell(ROUTE.again[hands], hands === "pad");
const onceSpoken = (hands: Once): string => (hands ? ` ${ROUTE.againSpoken[hands]}` : "");

/** At the bell: the time, what it is worth, one dry line, and how to have it once more. */
export function bellCard(e: Extract<RideEvent, { k: "route" }>, r: Route, first: boolean, hands: Once): Low {
  const m = medalsOf(r);
  const better: Medal | null = e.medal === "gold" ? null : e.medal === "silver" ? "gold" : e.medal === "bronze" ? "silver" : "bronze";
  const facts = [e.medal ? `<li><b>${MEDAL_WORD[e.medal]}</b></li>` : "", better ? `<li><b>${clockText(Math.max(0.1, e.seconds - m[better]))} s</b> ${ROUTE.from(better)}</li>` : "", hands ? `<li class="dy-once">${once(hands)}</li>` : ""].join("");
  return {
    kind: "bell",
    html: `<div class="dy-bell">${e.medal ? `<div class="dy-medal" data-of="${e.medal}"></div>` : ""}<div>${e.best && !first ? `<p class="dy-best">${ROUTE.newBest}</p>` : ""}<p class="dy-result"><span>${clockText(e.seconds)}</span></p></div></div><p class="dy-result-line">${escape(routeLine(r.name, e.medal, first))}</p><ul class="dy-facts">${facts}</ul>`,
    spoken: `${ROUTE.spoken(r.name, e.seconds, e.medal, e.best && !first)}${onceSpoken(hands)}`,
    stay: STAY.bell,
    medal: e.medal ?? undefined,
  };
}

/** The clock has stopped somewhere on the way. */
export function lostCard(hands: Once): Low {
  return { kind: "note", html: `<p class="dy-name-line">${ROUTE.lost}</p>${hands ? `<p class="dy-name-line dy-once">${once(hands)}</p>` : ""}`, spoken: `${ROUTE.lost}${onceSpoken(hands)}`, stay: STAY.note };
}

/**
 * Is it said that the clock has stopped? Whoever has only walked past a post and never come to a gate has not run, and is told
 * nothing. But on his board the same key was the way to the line-up a moment ago: what it is now (`again`) he hears at any gate.
 */
export const tellsLost = (gate: number, again: boolean, mode: string): boolean => gate > 0 || (again && mode === "surf");

/** A board has a name, and it is his now: that is a title. */
function boughtCard(id: string): Low | null {
  const b = boardOf(id as BoardId);
  if (b.id !== id) return null;
  return {
    kind: "name",
    html: `<p class="dy-name" data-his><span>${escape(b.name)}</span></p><i class="dy-hair"></i><p class="dy-name-line">${BOUGHT.board}</p>`,
    spoken: `${b.name}. ${BOUGHT.board}`,
    stay: STAY.first,
  };
}

export function createHud(root: HTMLElement, hooks: HudHooks): Hud {
  const home = document.createElement("div");
  home.className = "dy-hud";
  home.innerHTML = PICTURE;
  root.append(home);
  const get = <T extends Element = HTMLElement>(q: string): T => home.querySelector<T>(q)!;
  const veil = get(".dy-veil");
  const shades = { now: get('[data-of="now"]'), low: get('[data-of="low"]'), hint: get('[data-of="hint"]') };
  const cue = get(".dy-cue");
  const cueArc = get<SVGCircleElement>(".dy-cue-arc");
  const cueSize = get(".dy-cue-size");
  const cueWhen = get(".dy-cue-when");
  const live = get(".dy-live");
  const gauge = get(".dy-gauge");
  const gaugeWord = get(".dy-gauge b");
  const score = get(".dy-score");
  const rows = [...home.querySelectorAll<HTMLElement>(".dy-chain li")];
  const tube = get(".dy-tube");
  const tubeTime = get(".dy-tube-time");
  const low = get(".dy-low");
  const print = get(".dy-print");
  const paper = get(".dy-paper");
  const hint = get(".dy-hint");
  const status = get(".dy-sr");
  const said = get(".dy-said");

  /** On, off, and not said twice. */
  const lit = new Map<Element, boolean>();
  const light = (el: HTMLElement, on: boolean): void => {
    if ((lit.get(el) ?? false) === on) return;
    lit.set(el, on);
    // "out" is how it leaves; without a word at all it has never been here.
    el.dataset.at = on ? "in" : "out";
  };
  const write = (el: Element, last: string, now: string): string => {
    if (now !== last) el.textContent = now;
    return now;
  };

  // ---------- the corner ----------
  const calm = (): boolean => root.closest("[data-calm]") !== null;
  const whose = (): HintHands => (root.dataset.hands as HintHands | undefined) ?? "keys";
  const map = get<HTMLButtonElement>(".dy-mini");
  const mini = createMiniMap(map, calm);
  const untap = onTap(map, () => hooks.onMap());
  // A mouse that is used wakes the corner; one that lies still goes to sleep with it.
  let sleep = 0;
  const wake = (e: PointerEvent): void => {
    if (e.pointerType !== "mouse") return;
    root.dataset.awake = "1";
    window.clearTimeout(sleep);
    sleep = window.setTimeout(() => delete root.dataset.awake, 2400);
  };
  root.addEventListener("pointermove", wake, { passive: true });

  let quiet = 0;

  // ---------- his life, and where in the picture it is ----------
  const heardBy = get('.dy-sr[data-of="life"]');
  /** All that has been told in this frame: thanks and pay come in one moment, and the second would wipe out the first before it was read. */
  let told = "";
  const tell = (words: string, first = false): void => {
    told = (first ? [words, told] : [told, words]).filter(Boolean).join(" ");
    heardBy.textContent = told;
  };
  const eye = createEye(root);
  const pocket = createPocket(home, { calm, tell });
  const afoot = createAfoot(home, {
    calm,
    tell,
    hands: whose,
    again: () => hooks.onAgain?.(),
    act(words) {
      if (words === null) delete root.dataset.act;
      else root.dataset.act = words;
    },
    room: () => room,
  });
  // Last, for it has to know all the others.
  const room = createRoom(root, home);
  let land: Land | null = null;
  let life: Life | null = null;
  /** What had been rung before the last bell: whether it was the first time. */
  let runs: Life["routes"] = {};

  // ---------- the lower left ----------
  let card: Low | null = null;
  let cardFor = 0;
  let leaving = 0;
  let next: Low | null = null;
  let nextFor = 0;
  /** And after that. */
  let last: Low | null = null;
  const offer = (c: Low): void => {
    // A result is the news. A name can wait a little, and an old one is not said at all. The rules say one before the news
    // has been read only when he has just come where he wanted to go: then that comes first.
    if (next && NEWS.has(next.kind) && !NEWS.has(c.kind)) {
      if (c.kind !== "name") return;
      last = next;
    }
    next = c;
    nextFor = 0;
    if (card && NEWS.has(c.kind)) leave();
  };
  /** The result of the ride that has just ended: the picture that comes now is of that one. */
  let fresh: Low | null = null;
  /** Who has the upper left corner now, where a picture hangs on an upright page: the clock of a route, or the key for once more. */
  let corner: "clock" | "key" | "" = "";
  const lay = (c: Low): void => {
    paper.replaceChildren(...(c.print ? [c.print] : []));
    if (c.print && c.under) {
      const p = document.createElement("p");
      p.textContent = c.under;
      paper.append(p);
    }
    // It hangs under that (dyning.css), and stays where it is when that goes: he is looking at it.
    if (c.print) home.dataset.print = corner;
    else home.removeAttribute("data-print");
  };
  const leave = (): void => {
    if (!card || leaving > 0) return;
    leaving = STAY.leave;
    low.dataset.at = "out";
  };
  /** An invitation stands under the result as the last line of it, and the card moves up for it: for how wide a page that was reckoned. */
  let lifted = 0;
  const lift = (): void => {
    const was = low.offsetTop;
    low.style.setProperty("--dy-up", `${hint.offsetHeight}px`);
    low.dataset.up = "1";
    low.style.setProperty("--dy-from", `${was - low.offsetTop}px`);
    lifted = eye.w;
  };
  /** `lesson`: a hint waits for its place. */
  function lower(dt: number, s: HudState, riding: boolean, lesson: boolean): void {
    const dark = s.veil > 0.5;
    // Once he stands on his feet the ride is an old story, and through the dark nothing comes along to the land: neither how
    // it went nor what the place was called that he has left. On the next wave the last one is an old story as well.
    const stays = s.mode !== "foot" ? Infinity : dark ? 0 : STAY.read;
    if (stays === 0 || (riding && next && NEWS.has(next.kind))) next = null;
    if (stays === 0 || riding) last = null;
    if (card) {
      // It has stepped back for somebody who speaks (room.ts): nobody has read it yet.
      if (room.by("low") !== "line" && room.by("print") !== "line") cardFor += dt;
      if (leaving > 0) {
        leaving -= dt;
        if (leaving <= 0) {
          card = null;
          leaving = 0;
          low.innerHTML = "";
          delete low.dataset.up;
          lifted = 0;
          paper.replaceChildren();
          home.removeAttribute("data-print");
        }
      } else if (cardFor > card.stay || (riding && NEWS.has(card.kind) && cardFor > 1) || (card.kind === "result" && cardFor > stays) || (lesson && card.kind === "name" && cardFor > STAY.read)) leave();
      // What comes after it waits until it can have been read. Where he was before the dark he knows without it.
      else if (next && (next.kind === "name" || !NEWS.has(card.kind)) && cardFor > STAY.read) leave();
      else if (dark && card.kind === "name" && cardFor > 0.5) leave();
    }
    if (!next) return;
    nextFor += dt;
    // What has waited in vain is no news any more. Nor is what comes up for a blink before the next wave has him: he would see it and not read it.
    const wave = nextFor > STAY.leave * 2 && NEWS.has(next.kind) && s.incoming !== null && s.incoming.seconds < STAY.blink;
    if (nextFor > STAY.wait || wave) next = last = null;
    else if (!card && (next.kind !== "name" || !riding)) {
      card = next;
      next = last;
      last = null;
      nextFor = 0;
      cardFor = 0;
      low.innerHTML = card.html;
      if (card.medal) low.querySelector(".dy-medal")?.append(medal(card.medal));
      low.dataset.kind = card.kind;
      low.dataset.at = "in";
      lay(card);
      status.textContent = card.spoken;
    }
  }

  // ---------- tricks, rising ----------
  /** Which row hangs lowest, and how long since the last one came. */
  let newest = 0;
  let trickAge = 99;
  const hang = (e: Extract<RideEvent, { k: "trick" }>): void => {
    newest = (newest + 1) % ROWS;
    rows.forEach((r, i) => {
      const slot = (newest - i + ROWS) % ROWS;
      if (slot > 0 && r.dataset.slot !== undefined && r.dataset.slot !== "off") r.dataset.slot = slot === ROWS - 1 ? "off" : String(slot);
    });
    const row = rows[newest];
    row.children[0].textContent = `${TRICK_WORD[e.name]}${e.count > 1 ? ` × ${e.count}` : ""}`;
    row.children[1].textContent = e.points >= 0.01 ? `+${e.points.toFixed(2)}` : "";
    // Taken down and hung up again, so that it comes from below whatever it was before.
    delete row.dataset.slot;
    void row.offsetWidth;
    row.dataset.slot = "0";
    trickAge = 0;
    if (!root.closest("[data-calm]")) score.animate?.([{ transform: "scale(1)" }, { transform: "scale(1.055)", offset: 0.22 }, { transform: "scale(.996)", offset: 0.62 }, { transform: "scale(1)" }], { duration: 480, easing: "ease-out" });
  };
  const drop = (): void => {
    for (const r of rows) if (r.dataset.slot !== undefined) r.dataset.slot = "off";
    trickAge = 99;
  };

  // ---------- once a frame ----------
  let list: RideEvent[] | null = null;
  let read = 0;
  let shown = 0;
  let scoreWas = -1;
  let high = 0;
  let highWas = -1;
  let highSaid = -1;
  let inside = 0;
  let insideFor = 0;
  let lingers = 0;
  let tubeText = "";
  /** The seconds he has been in tubes on this ride, as the judge counts them: at the last picture, when this tube began, and at the end of a ride that is over now. */
  let tubes = 0;
  let before = 0;
  let over: number | null = null;
  /** This tube has just come to its end. */
  let ends = false;
  let veilWas = -1;
  let cueWas = -1;
  let cueGone = 9;
  let sizeText = "";
  let whenText = "";
  let hintWas = "";
  let underWas = "";
  let ridden = false;
  let wide: boolean | null = null;
  let mode = "";

  function happen(events: RideEvent[], f: Frame, again: boolean): void {
    told = "";
    // The list is a new one whenever something is in it, and is handed over again while nothing moves: each thing once.
    const from = events === list ? read : 0;
    list = events;
    read = events.length;
    for (let i = from; i < events.length; i++) {
      const e = events[i];
      pocket.happen(e, f, eye);
      afoot.happen(e, f, eye);
      if (e.k === "trick") hang(e);
      else if (e.k === "barrel-in") {
        insideFor = 0;
        before = tubes;
        inside = 1;
      } else if (e.k === "barrel-out") {
        ends = true;
        inside = 0;
        lingers = 1.5;
      } else if (e.k === "fall") {
        ends ||= inside === 1;
        inside = 0;
        lingers = 0;
        drop();
      } else if (e.k === "ride-over") {
        over = e.ride.barrel;
        drop();
        // The figure in the corner runs after the real one. What stands there last is the one the card speaks of.
        score.textContent = scoreText(e.ride.cut?.from ?? e.ride.score);
        fresh = e.ride.seconds >= 2 || e.ride.score >= 1 ? resultCard(e) : null;
        if (fresh) offer(fresh);
      } else if (e.k === "float") offer(floatCard(e.found, e.total, e.found === 1));
      else if (e.k === "place") {
        // While something is up the rules say a name only when he has just come where he wanted to go. He reads that first, and
        // after it the news he has had no time for.
        if (card && leaving <= 0 && NEWS.has(card.kind) && cardFor < STAY.read) next = card;
        leave();
        offer(nameCard(e.id, e.name, e.first, land));
      } else if (e.k === "route") {
        const r = afoot.route(e.id);
        if (e.did === "start") runs = life?.routes ?? {};
        else if (e.did === "end" && r) offer(bellCard(e, r, !(runs[e.id]?.runs ?? 0), again ? whose() : null));
        else if (e.did === "lost" && tellsLost(e.gate, again, mode)) offer(lostCard(again ? whose() : null));
        else if (e.did === "again") {
          // He is at the flag, and what was written about the last time is about the last time.
          if (next && ROUTES.has(next.kind)) next = null;
          if (card && ROUTES.has(card.kind)) leave();
        }
      } else if (e.k === "bought") {
        const c = boughtCard(e.what);
        if (c) offer(c);
      }
    }
  }

  return {
    sea: (world) => mini.sea(world),
    land(l) {
      if (l === land) return;
      land = l;
      afoot.land(l);
      mini.mark(l ? marksOf(l) : []);
    },
    town: (t) => mini.town(t),
    know(save, l) {
      mini.know(save.places, save.floats);
      if (l && l !== life) {
        life = l;
        afoot.know(l);
      }
    },
    frame(s, f) {
      const dt = f.dt;
      eye.from(f.camera);
      if (s.mode !== mode) home.dataset.mode = mode = s.mode;
      const has = s.route ? "clock" : s.again !== null ? "key" : "";
      // The clock comes where a picture hangs on an upright page, and it is what he looks at now.
      if (has === "clock" && corner !== has && card?.print && eye.h >= eye.w) leave();
      corner = has;
      happen(f.events, f, s.again !== null);
      mini.frame(s, f);
      pocket.frame(s, dt);
      afoot.frame(s, f, eye, card !== null || next !== null, s.ware ? (hooks.at?.() ?? null) : null);
      const { ride } = s;
      const riding = ride !== null;

      // ---------- the ride, or what is coming ----------
      if (ride) {
        if (!ridden) {
          shown = 0;
          scoreWas = -1;
          high = f.wave.H;
        }
        shown += (ride.score - shown) * (1 - Math.exp(-7 * dt));
        const c = Math.round(shown * 100);
        if (c !== scoreWas) {
          scoreWas = c;
          score.textContent = scoreText(c / 100);
        }
        high += (Math.min(TALLEST, f.wave.H) - high) * (1 - Math.exp(-3 * dt));
        const step = Math.round(high * 40);
        if (step !== highWas) {
          highWas = step;
          gauge.style.setProperty("--h", (high / TALLEST).toFixed(3));
        }
        // Said again only when it has really changed: a tenth that trembles is all anybody would look at.
        if (Math.abs(high - highSaid) > 0.14) {
          highSaid = high;
          gaugeWord.textContent = `${metresText(high)} m`;
        }
      }
      ridden = riding;
      light(live, riding);
      trickAge += dt;
      if (trickAge > STAY.trick && trickAge < 90) drop();

      const soon = !riding && s.mode !== "foot" && s.incoming !== null && s.veil < 0.4 && s.incoming.seconds < PERIOD;
      cueGone = soon ? 0 : cueGone + dt;
      if (soon && s.incoming) {
        const k = Math.round((1 - Math.min(1, s.incoming.seconds / PERIOD)) * 250);
        if (k !== cueWas) {
          cueWas = k;
          cueArc.style.strokeDashoffset = (1 - k / 250).toFixed(3);
        }
        sizeText = write(cueSize, sizeText, INCOMING.size(Math.round(s.incoming.height * 2) / 2));
        whenText = write(cueWhen, whenText, INCOMING.when(s.incoming.seconds));
      }
      light(cue, cueGone < 0.6 && !riding);

      // ---------- the clock inside ----------
      // He comes out by himself, or it falls on him. Whoever is carried out of there, by the map or back to where a wave comes, says neither.
      if (s.veil > 0.5 || s.mode === "foot") inside = lingers = 0;
      // On a ride it shows what the judge counts, rounded as on the card: the two are read one after the other. A board that hops in there is in the air for a moment, and he waits for it.
      const counted = s.ride?.barrel ?? over;
      if (counted !== null && (inside || ends)) insideFor = Math.max(insideFor, counted - before);
      else if (inside) insideFor += dt;
      if (!inside) lingers -= dt;
      const covered = (inside === 1 && insideFor > 0.3) || lingers > 0;
      if (covered || ends) {
        const text = insideFor.toFixed(1);
        if (text !== tubeText) {
          tubeTime.textContent = tubeText = text;
          // The longer he is in there the more it weighs.
          const k = Math.min(1, insideFor / 4.5);
          tubeTime.style.fontWeight = String(Math.round(400 + 300 * k));
          tubeTime.style.transform = `scale(${(0.5 + 0.5 * Math.sqrt(k)).toFixed(3)})`;
        }
      }
      light(tube, covered);
      tubes = s.ride?.barrel ?? 0;
      if (!s.ride) before = 0;
      over = null;
      ends = false;

      // ---------- names, floats, results, and one thing to learn: one of them at a time ----------
      const lesson = s.hint && s.hint in HINTS && !covered ? (s.hint as HintKey) : null;
      lower(dt, s, riding, lesson !== null);
      // It lies there as long as the result does, and is out of the way the moment there is a wave to look at instead.
      light(print, !!card?.print && leaving <= 0 && !riding);
      // What a key does here and now comes before what it could be taught to do. Where he could go next is read under how
      // the ride went: between two waves there is no other quiet moment. Under one that is leaving already nothing begins.
      const beside = card?.kind === "result" && (leaving <= 0 || hintWas !== "") && s.invite === true && s.mode !== "foot";
      const key = (card && !beside) || afoot.asks || afoot.post ? null : lesson;
      const hands = (root.dataset.hands as HintHands | undefined) ?? "keys";
      const ashore = s.mode === "foot" && key ? ASHORE[key] : undefined;
      const want = key ? `${key} ${hands} ${ashore ? "ashore" : ""}` : "";
      if (want !== hintWas) {
        // The old one leaves with its words on; a new one takes its place at once.
        if (key) {
          const words = (ashore ?? HINTS[key])[hands];
          hint.innerHTML = `<span>${spell(root.dataset.lefty ? mirrored(words) : words, hands === "pad")}</span>`;
          hint.dataset.at = "";
          hint.toggleAttribute("data-beside", beside);
          void hint.offsetWidth;
          if (beside) lift();
        }
        light(hint, false);
        light(hint, key !== null);
        hintWas = want;
      }
      // A phone that is turned has its lines broken somewhere else.
      if (lifted > 0 && lifted !== eye.w) lift();

      // ---------- all of them on one page ----------
      room.frame(afoot.tag, afoot.line);

      // ---------- under water, and the shade under the words ----------
      // The picture itself goes dim as he goes under (render/post.ts). This is for the deep end: teal, where that one ends in black.
      const deep = Math.max(0, Math.min(1, (s.veil - 0.35) / 0.65));
      const v = Math.round(deep * deep * (3 - 2 * deep) * 100);
      if (v !== veilWas) {
        veilWas = v;
        veil.style.opacity = String(v / 100);
      }
      if (riding !== wide) {
        wide = riding;
        shades.now.toggleAttribute("data-small", !riding);
      }
      light(shades.now, riding || cueGone < 0.6);
      // It lies under what is written, and that is not in the same place for all of them. A picture without a word beside it wants none.
      const under = card ? card.kind : afoot.post ? "post" : underWas;
      if (under !== underWas) shades.low.dataset.for = underWas = under;
      light(shades.low, (!!card?.html && leaving <= 0) || afoot.post);
      light(shades.hint, (key !== null && !beside) || covered || afoot.asks);
      // On an upright page under two thumbs a lesson waits while somebody speaks: the style sheet hides it there. And whatever
      // has stepped back for something that is read first (`data-back`) can not be read either.
      const waits = (afoot.talks && s.mode === "foot" && hands === "touch" && eye.h >= eye.w) || hint.dataset.back !== undefined;
      return { hint: key !== null && !waits, name: !card && !next && !lesson && !afoot.post };
    },
    photo(of) {
      if (!fresh) return;
      fresh.print = of;
      fresh.stay = Math.max(fresh.stay, STAY.photo);
      fresh.spoken += ` ${PHOTO.said}`;
      if (card === fresh) {
        lay(card);
        status.textContent = card.spoken;
      }
      fresh = null;
    },
    snap(of, name) {
      offer({ kind: "snap", html: "", spoken: SNAP.said(name), stay: STAY.photo, print: of, under: name });
    },
    say(word) {
      said.textContent = word;
      light(said, true);
      window.clearTimeout(quiet);
      quiet = window.setTimeout(() => light(said, false), 1800);
    },
    show(on) {
      home.dataset.on = on ? "1" : "";
      home.inert = !on;
    },
    destroy() {
      window.clearTimeout(sleep);
      window.clearTimeout(quiet);
      root.removeEventListener("pointermove", wake);
      untap();
      mini.destroy();
      pocket.destroy();
      afoot.destroy();
      room.destroy();
      eye.destroy();
      delete root.dataset.awake;
      home.remove();
    },
  };
}

/** The two doors on land one can be carried to: his own, and the one that has the boards behind it. */
export function doorsOf(land: Land): { id: "home" | "shop"; x: number; z: number }[] {
  const boards = land.spots.filter((s) => s.k === "board");
  const n = boards.length;
  return [
    ...(n ? [{ id: "shop" as const, x: boards.reduce((a, s) => a + s.p[0], 0) / n, z: boards.reduce((a, s) => a + s.p[2], 0) / n }] : []),
    { id: "home", x: HOME_AT[0], z: HOME_AT[1] },
  ];
}

/** What of the island the small map has a sign for: his home, the shop, and every post with a flag. */
export function marksOf(land: Land): Mark[] {
  return [...doorsOf(land).map(({ id, x, z }) => ({ kind: id, x, z })), ...land.routes.map((r) => ({ kind: "flag" as const, x: r.start[0], z: r.start[2], name: r.name }))];
}

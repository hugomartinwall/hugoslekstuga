/**
 * The one page behind the game: a printed sea chart with the sea still
 * moving in it, and beside it what can be set (pause.tsx). The four waves
 * are named on their own water, and pressing one is being there. So are two
 * doors on land: his own, and the board shop's.
 *
 * It opens out of the small map in the corner and goes back into it. On a
 * big page the chart is the whole of it; on a phone it is the upper part,
 * and the rest is a drawer below that is pulled up over it, or beside it
 * when the phone lies on its side.
 *
 * His phone lies on it (phone.tsx): it is picked up with a press, and put
 * down again before anything else closes.
 *
 * The picture is map.ts, where things go is chart-plan.ts, and this is the
 * ink on top and the six real buttons. It is all there without the
 * picture as well: a machine that cannot draw it gets the names, the
 * numbers and the way there on plain blue.
 */
import { useEffect, useEffectEvent, useId, useLayoutEffect, useMemo, useRef, useState } from "react";
import { BOARDS } from "../content/boards";
import { BREAKS } from "../content/breaks";
import { FLOATS as GLASS, MAP, PAUSE, PICTURE, chartLabel, scoreText, type HintHands } from "../content/copy";
import { FLOATS } from "../content/floats";
import { PLACES } from "../content/places";
import type { HandsPrefs } from "../input/controls";
import type { Land } from "../land/format";
import { unpackWorld, type World } from "../sea/field";
import type { BoardId, BreakId, DyningHandle, DyningView } from "../types";
import { FLAG, REACH, makeWay, placeOf, planChart, shapeOf, toPage, type Box, type DoorId, type FlagMark, type Mark } from "./chart-plan";
import { comingTo, type Coming } from "./forecast";
import { ICON, boardDrawing } from "./glyphs";
import { doorsOf } from "./hud";
import { useLinger } from "./linger";
import { createIsland, type Island } from "./map";
import { onward, Pause, type PauseActs } from "./pause";
import { Phone, PhoneLying, type Errand, type PhoneActs, type PhoneRadio } from "./phone";
import type { Town } from "./town";
import { trap } from "./trap";
import { useTap } from "./use-tap";

export type { Island } from "./map";

export type ChartProps = PauseActs &
  PhoneActs & {
  view: DyningView;
  hands: HintHands;
  /** How somebody wants the keys and the thumbs. */
  prefs: HandsPrefs;
  /** The hour when it was opened, 0..1. */
  day: number;
  /** Sea time then, s: the swell goes on from there. */
  time: number;
  calm: boolean;
  near: BreakId;
  /** How much the island talks about him, 0..5. */
  stoke: number;
  /** The island with all that stands on it, once it is there: his home, the shop, the flags. And all of it from above. */
  land: Land | null;
  town: Town | null;
  /** What somebody has asked him for, while he is on it. */
  errand: Errand | null;
  /** The station his phone is tuned to, if it is on. */
  tuned: PhoneRadio["on"];
  onTune: PhoneRadio["tune"];
  leaving: boolean;
  /** Made the first time the map is opened, and then kept by the page. */
  island: Island | null;
  onIsland(i: Island): void;
  game(): DyningHandle | null;
  onGo(id: Goal): void;
};

/** Where one can be carried. */
export type Goal = BreakId | DoorId;
const isDoor = (g: Goal | null): g is DoorId => g === "home" || g === "shop";

/** The game has the sea unpacked already; without it, it is read again, from the browser's own cache as a rule. */
async function worldOf(game: (DyningHandle & { readonly world?: World }) | null): Promise<World> {
  if (game?.world) return game.world;
  const res = await fetch("/dyning/world.v1.bin");
  if (!res.ok) throw new Error(`dyning: the chart answered ${res.status}`);
  return unpackWorld(await res.arrayBuffer());
}

/** Four prints, hung by hand: each a little off in its own way, degrees. */
const TILT: Readonly<Record<Goal, number>> = { plask: 1.3, langdans: -1.1, strupen: -1.9, mormor: 1.7, home: -1.4, shop: 1.2 };

/** A picture of slow water needs no more than thirty a second, on any screen; ms between drawings. */
const EVERY = 32;
/** How long the phone takes to be put down, ms (dyning.css: --dy-put). */
const PUT = 300;

/** Held here and not made on the way: React writes markup anew for every new object, and a drawing that is renewed under a press takes the click with it. */
const CLOSE = { __html: ICON.close };
const NO_FLAGS: readonly FlagMark[] = [];

export function Chart(p: ChartProps) {
  const { view, island, calm, leaving, near } = p;
  const id = useId();
  const host = useRef<HTMLDivElement>(null);
  const panel = useRef<HTMLDivElement>(null);
  const list = useRef<HTMLUListElement>(null);
  const wave = useRef<HTMLDivElement>(null);
  const [page, setPage] = useState<{ w: number; h: number; list: number; wall: number; keep: Box[] } | null>(null);
  // The pointer and the keyboard each have a place in mind; the pointer is the one that was moved.
  const [over, setOver] = useState<Goal | null>(null);
  const [focus, setFocus] = useState<Goal | null>(null);
  const on = over ?? focus;
  // The wall keeps the one that was asked about last, or there would be no way from a wave to its picture's link.
  const [last, setLast] = useState<Goal | null>(null);
  /** Going without the picture: it cannot be had, or it is a while. */
  const [plain, setPlain] = useState(false);
  /** Somebody is moving the sun: the page is out of the way for as long. */
  const [looking, setLooking] = useState(false);
  /** The phone is in his hand, and what it knew about the sea when he picked it up. */
  const [held, setHeld] = useState(false);
  const [coming, setComing] = useState<Coming[] | null>(null);
  const phone = useLinger(held, PUT);
  /** It has been: then the focus goes back to where it lay, and not to the first line. */
  const [laid, setLaid] = useState(false);

  // ---------- the panel ----------
  const close = useEffectEvent(p.onBack);
  const shut = useTap<HTMLButtonElement>(p.onBack);
  useEffect(() => {
    const el = panel.current;
    if (!el || leaving || held) return;
    return trap(el, { onClose: () => close(), keys: { m: () => close(), p: () => close() }, first: () => el.querySelector<HTMLElement>(laid ? "[aria-haspopup=dialog]" : ".dy-go") });
  }, [leaving, held, laid]);
  const walk = (e: React.KeyboardEvent): void => {
    const by = e.key === "ArrowDown" || e.key === "ArrowRight" ? 1 : e.key === "ArrowUp" || e.key === "ArrowLeft" ? -1 : 0;
    if (!by) return;
    e.preventDefault();
    const all = [...(list.current?.querySelectorAll<HTMLElement>("button") ?? [])];
    all[(all.indexOf(document.activeElement as HTMLElement) + by + all.length) % all.length]?.focus();
  };

  // ---------- the picture ----------
  const made = useEffectEvent(p.onIsland);
  const game = useEffectEvent(p.game);
  useEffect(() => {
    if (island) return;
    let here = true;
    const late = window.setTimeout(() => setPlain(true), 1200);
    void worldOf(game())
      .then((world) => {
        if (!here) return;
        const i = createIsland(world);
        if (i) made(i);
        else setPlain(true);
      })
      .catch(() => here && setPlain(true));
    return () => {
      here = false;
      window.clearTimeout(late);
    };
  }, [island]);

  const shape = page ? shapeOf(page.w, page.h) : undefined;
  const wide = shape === "wide";
  // How big the page is, and how much of it the words have already. Asked again when what stands on it is another thing.
  useLayoutEffect(() => {
    const el = panel.current;
    if (!el) return;
    const measure = (): void => {
      const w = el.clientWidth;
      const h = el.clientHeight;
      if (w === 0 || h === 0) return;
      const box = (e: HTMLElement | null, room: number): Box[] => (e ? [{ x: e.offsetLeft - room, y: e.offsetTop - room, w: e.offsetWidth + room * 2, h: e.offsetHeight + room * 2 }] : []);
      const shape = shapeOf(w, h);
      const side = el.querySelector<HTMLElement>(".dy-side");
      const column: Box[] = side ? [{ x: side.offsetLeft - 14, y: 0, w: side.offsetWidth + 28, h }] : [];
      setPage({
        w,
        h,
        // What the column, the drawer or the list beside takes of the page.
        list: !side ? 0 : shape === "wide" ? side.offsetLeft + side.offsetWidth : shape === "low" ? w - side.offsetLeft : h - side.offsetTop,
        wall: wave.current ? w - wave.current.offsetLeft : 0,
        keep: [...(shape === "wide" ? [...column, ...box(wave.current, 14)] : shape === "low" ? column : box(side, 6)), { x: w - 96, y: 0, w: 96, h: 92 }, { x: w - 250, y: h - 86, w: 250, h: 86 }, ...(shape === "wide" ? box(el.querySelector<HTMLElement>(".dy-phone-lying"), 10) : [])],
      });
    };
    measure();
    const watch = new ResizeObserver(measure);
    watch.observe(el);
    return () => watch.disconnect();
  }, [shape]);

  const world = island?.world ?? null;
  const seen = view.save.places;
  const { land } = p;
  const doors = useMemo(() => (land ? doorsOf(land) : []), [land]);
  const posts = useMemo(() => (land ? land.routes.map((r) => ({ id: r.id, x: r.start[0], z: r.start[2] })) : []), [land]);
  const plan = useMemo(() => (page && (world || plain) ? planChart({ ...page, world, seen, doors, flags: posts }) : null), [page, world, plain, seen, doors, posts]);

  const { here } = view;
  const waits = p.errand?.at ?? null;
  /** He may stand on one of the names, and so may a door or where somebody waits: then the name goes out of the way. */
  const way = useMemo(() => {
    if (!plan || !page) return null;
    const marks: Mark[] = [[...toPage(plan.view, plan.w, plan.h, here.x, here.z), REACH.him * (plan.shape === "wide" ? 1.2 : 1)]];
    if (waits) marks.push([...toPage(plan.view, plan.w, plan.h, waits[0], waits[2]), REACH.wanted]);
    return makeWay(plan, marks, page.keep);
  }, [plan, page, here, waits]);
  const flags = (way ?? plan)?.flags ?? NO_FLAGS;

  const { time } = p;
  useEffect(() => {
    const el = host.current;
    if (!el || !island || !plan) return;
    el.prepend(island.canvas);
    island.size(plan.w, plan.h, window.devicePixelRatio || 1);
    island.look(plan.view);
    island.draw(time, 0, 0);
    el.dataset.on = "1";
    if (calm) return;
    // The light comes from where a chart has it, the north-west, and leans a little to whoever holds the sheet.
    let wantX = 0;
    let wantY = 0;
    let x = 0;
    let y = 0;
    let last = 0;
    let first = 0;
    let raf = 0;
    const lean = (e: PointerEvent): void => {
      wantX = (e.clientX / plan.w) * 2 - 1;
      wantY = (e.clientY / plan.h) * 2 - 1;
    };
    const tick = (now: number): void => {
      raf = requestAnimationFrame(tick);
      if (now - last < EVERY) return;
      const k = 1 - Math.exp(-(last ? now - last : 0) / 260);
      last = now;
      first ||= now;
      x += (wantX - x) * k;
      y += (wantY - y) * k;
      island.draw(time + (now - first) / 1000, x, y);
    };
    raf = requestAnimationFrame(tick);
    window.addEventListener("pointermove", lean, { passive: true });
    return () => {
      cancelAnimationFrame(raf);
      window.removeEventListener("pointermove", lean);
    };
  }, [island, plan, calm, time]);

  // The houses are printed on top of the relief. They do not move, so once is enough.
  const built = useRef<HTMLCanvasElement>(null);
  const { town } = p;
  useEffect(() => {
    const c = built.current;
    if (!c || !plan) return;
    const dpr = Math.min(3, window.devicePixelRatio || 1);
    c.width = Math.round(plan.w * dpr);
    c.height = Math.round(plan.h * dpr);
    const g = c.getContext("2d");
    if (!g || !town) return;
    const { x, z, scale } = plan.view;
    const k = scale * dpr;
    g.setTransform(k, 0, 0, k, (plan.w * dpr) / 2 - x * k, (plan.h * dpr) / 2 - z * k);
    g.imageSmoothingQuality = "high";
    if (k > 0.6) town.draw(g, x, z, 4000);
    else town.far(g);
  }, [plan, town]);

  const best = (b: BreakId): string => {
    const r = view.save.breaks[b];
    return r && r.rides > 0 ? MAP.best(r.score) : MAP.unridden;
  };
  const found = view.save.floats.length;
  const spot = BREAKS.find((b) => b.id === near)!;
  const far = Math.hypot(here.x - spot.x, here.z - spot.z) > spot.r * 1.2;
  /** On land no wave says where he is. */
  const ashore = view.mode === "foot" && land ? placeOf(land.named, here.x, here.z) : null;
  const names = PLACES.filter((s) => seen.includes(s.id)).map((s) => s.name);
  const meant = on ?? last ?? near;
  const door = isDoor(meant) ? meant : null;
  const wall = BREAKS.find((b) => b.id === meant) ?? spot;
  const told = door ? MAP.doors[door].line : on ? wall.line : MAP.lead;
  const hung = view.photos[wall.id];
  const ridden = view.save.breaks[wall.id];
  /** What is behind the door: his own at home, and in the shop all that are not. */
  const left = BOARDS.filter((b) => !view.life.boards.includes(b.id));
  const boards: BoardId[] = (door === "home" ? BOARDS.filter((b) => view.life.boards.includes(b.id)) : left.length ? left : BOARDS).map((b) => b.id);
  /** What the pointer and the keyboard do on each of them. */
  const mind = (g: Goal) => ({
    onPointerEnter: () => {
      setOver(g);
      setLast(g);
    },
    onPointerLeave: () => setOver(null),
    onFocus: () => {
      setFocus(g);
      setLast(g);
    },
    onBlur: () => setFocus(null),
  });
  const pickUp = (): void => {
    const sea = island?.world ?? p.game()?.world ?? null;
    setComing(sea ? comingTo(sea, p.time, p.game()?.forecast()) : null);
    setHeld(true);
    setLaid(true);
  };
  const lying = <PhoneLying view={view} day={p.day} errand={p.errand} wide={wide} onOpen={pickUp} />;
  const radio: PhoneRadio = { on: p.tuned, tune: p.onTune, onAir: () => p.game()?.onAir() ?? null };
  const at = (x: number, z: number): [number, number] => (plan ? toPage(plan.view, plan.w, plan.h, x, z) : [0, 0]);
  const [hx, hy] = at(here.x, here.z);
  const wanted = waits && at(waits[0], waits[2]);

  /** The four on their own water and the two doors or, where the chart is too small to be pressed, all six as a list. */
  const waves = (
    <ul ref={list} className="dy-map-list" aria-label={MAP.lead} onKeyDown={walk}>
      {BREAKS.map((b) => {
        // The box is where the name is printed.
        const box = wide ? plan?.breaks.find((q) => q.id === b.id)?.box : undefined;
        const [dx, dy] = way?.by[b.id] ?? [0, 0];
        const r = view.save.breaks[b.id];
        const photo = view.photos[b.id];
        return (
          <li key={b.id}>
            <button
              type="button"
              data-break={b.id}
              className={wide ? "dy-map-spot" : "dy-map-row"}
              style={box && { left: box.x + dx, top: box.y + dy, width: box.w, height: box.h }}
              aria-label={MAP.carry(b.name, b.gloss, b.line, best(b.id))}
              onClick={() => p.onGo(b.id)}
              {...mind(b.id)}
            >
              {!wide && (
                <>
                  <b>{b.name}</b>
                  <i>{b.gloss}</i>
                  <span>{b.line}</span>
                  <em>{r && r.rides > 0 ? scoreText(r.score) : ""}</em>
                </>
              )}
            </button>
            {/* No picture yet: a bare place for one, once there is a first. Before that four bare places look like four pictures that never came. */}
            {!wide && !photo && BREAKS.some((q) => view.photos[q.id]) && <span className="dy-map-small" data-empty="1" aria-hidden="true" />}
            {!wide && photo && (
              <a className="dy-map-small" href={photo} download={PICTURE.file(b.id, r?.score ?? 0)} aria-label={PICTURE.saveOf(b.name, r?.score ?? 0)}>
                <span className="dy-paper" style={{ rotate: `${TILT[b.id]}deg` }}>
                  {/* The visitor's own picture, off his own device: there is nothing to optimise and nobody to ask. */}
                  {/* eslint-disable-next-line @next/next/no-img-element */}
                  <img src={photo} alt="" width={72} height={48} />
                </span>
                <svg viewBox="0 0 16 16" aria-hidden="true">
                  <path d="M8 2.6v7.6M4.9 7.4 8 10.5l3.1-3.1M3.4 13.2h9.2" />
                </svg>
              </a>
            )}
          </li>
        );
      })}
      {doors.map(({ id: d }) => {
        const box = wide ? plan?.doors.find((q) => q.id === d)?.box : undefined;
        return (
          <li key={d}>
            <button type="button" data-door={d} className={wide ? "dy-map-spot" : "dy-map-row"} style={box && { left: box.x, top: box.y, width: box.w, height: box.h }} aria-label={`${MAP.doors[d].carry} ${MAP.doors[d].line}`} onClick={() => p.onGo(d)} {...mind(d)}>
              {!wide && (
                <>
                  <b>{MAP.doors[d].name}</b>
                  <span>{MAP.doors[d].line}</span>
                </>
              )}
            </button>
          </li>
        );
      })}
    </ul>
  );

  /** What he has picked up off the sea. */
  const glass = (
    <div className="dy-map-floats">
      <p>
        {MAP.floats}
        <b>{GLASS.count(found, FLOATS.length)}</b>
      </p>
      <p className="dy-dots" aria-hidden="true">
        {FLOATS.map((_, i) => (
          <i key={i} data-on={i < found || undefined} />
        ))}
      </p>
    </div>
  );

  return (
    <div className="dy-map" data-leaving={leaving || undefined} data-shape={shape} data-drawn={plan ? "1" : undefined} data-looking={looking || undefined} inert={leaving}>
      <div ref={host} className="dy-map-picture">
        <canvas ref={built} className="dy-map-built" aria-hidden="true" />
      </div>
      {plan && (
        <svg className="dy-map-ink" width={plan.w} height={plan.h} viewBox={`0 0 ${plan.w} ${plan.h}`} aria-hidden="true">
          <defs>
            <radialGradient id={`${id}glass`} cx="34%" cy="30%" r="80%">
              <stop offset="0" stopColor="#f2fff9" />
              <stop offset=".3" stopColor="#8ff0d8" />
              <stop offset="1" stopColor="#1f9c8f" />
            </radialGradient>
            {plan.breaks.map((b) => (
              <path key={b.id} id={id + b.id} d={b.curve.d} />
            ))}
            {plan.waters.map((b) => (
              <path key={b.text} id={id + b.text} d={b.curve.d} />
            ))}
          </defs>
          <g className="dy-map-depths">
            {(way ?? plan).depths.map((d, i) => (
              <text key={i} x={d.x} y={d.y}>
                {d.m}
              </text>
            ))}
          </g>
          {plan.waters.map((b) => (
            <text key={b.text} className="dy-map-water" fontSize={b.size}>
              <textPath href={`#${id}${b.text}`} startOffset="50%" textAnchor="middle">
                {b.text}
              </textPath>
            </text>
          ))}
          <g className="dy-map-places">
            {plan.unknown.map(([x, y], i) => (
              <text key={i} x={x} y={y + 4.5} textAnchor="middle" className="dy-map-unknown">
                {MAP.unknown}
              </text>
            ))}
            {plan.places.map((s) => (
              <g key={`${s.dot[0]} ${s.dot[1]}`} data-pale={s.pale || undefined}>
                <circle cx={s.dot[0]} cy={s.dot[1]} r="2.4" />
                {s.text && (
                  <text x={s.x} y={s.y} textAnchor={s.anchor}>
                    {s.text}
                  </text>
                )}
              </g>
            ))}
          </g>
          {/* Under the flags: at the wreck there is one of each. */}
          {view.save.floats.map((i) => {
            const f = FLOATS[i];
            if (!f) return null;
            const [x, y] = at(f.x, f.z);
            return <circle key={i} className="dy-map-float" cx={x} cy={y} r={wide ? 4 : 3.2} fill={`url(#${id}glass)`} />;
          })}
          {/* Every post with a flag, his own door, and the one with the boards behind it: what there is to go ashore for. */}
          <g className="dy-map-town">
            {flags.map((f) => (
              <path key={f.id} data-flag={view.life.routes[f.id]?.medal ?? "none"} transform={`translate(${f.at[0].toFixed(1)} ${f.at[1].toFixed(1)}) scale(${wide ? 1 : FLAG.small})`} d="M0 0V-10L7-7.6 0-5.2" />
            ))}
            {plan.doors.map((d) => (
              <g key={d.id} className="dy-map-door" data-on={on === d.id || undefined} data-pale={d.pale || undefined}>
                {wide && <path className="dy-map-leader" d={d.line} />}
                <path className="dy-map-mark" transform={`translate(${d.at[0].toFixed(1)} ${d.at[1].toFixed(1)}) scale(${wide ? 1.15 : 0.95})`} d={DOOR[d.id]} />
                {wide && (
                  <text x={d.x} y={d.y} textAnchor="middle">
                    {d.text}
                  </text>
                )}
              </g>
            ))}
          </g>
          {plan.breaks.map((b) => (
            <g key={b.id} className="dy-map-break" data-on={on === b.id || undefined} data-pale={b.pale || undefined}>
              {/* Whoever waits right there is mark enough. */}
              {Math.hypot(b.peak[0] - hx, b.peak[1] - hy) > 15 && <circle className="dy-map-peak" cx={b.peak[0]} cy={b.peak[1]} r={wide ? 6 : 4.5} />}
              <g transform={way ? `translate(${way.by[b.id].map((v) => v.toFixed(1)).join(" ")})` : undefined}>
                <text className="dy-map-name" fontSize={b.size}>
                  <textPath href={`#${id}${b.id}`} startOffset="50%" textAnchor="middle">
                    {b.spot.name}
                  </textPath>
                </text>
                {wide && (
                  <g transform={`translate(${b.at[0]} ${b.at[1]}) rotate(${((b.curve.angle * 180) / Math.PI).toFixed(2)})`} textAnchor="middle" className="dy-map-said">
                    <text y={23}>{b.spot.gloss}</text>
                    <text y={43} data-best={view.save.breaks[b.id]?.rides ? "1" : undefined}>
                      {best(b.id)}
                    </text>
                  </g>
                )}
              </g>
            </g>
          ))}
          {wanted && (
            <g className="dy-map-wanted" transform={`translate(${wanted[0].toFixed(1)} ${wanted[1].toFixed(1)})`}>
              <circle r="7.5" />
              <circle r="4.8" style={{ fill: p.errand?.dye }} />
            </g>
          )}
          <g className="dy-map-you" transform={`translate(${hx.toFixed(1)} ${hy.toFixed(1)})`}>
            <circle className="dy-map-pulse" r="11" />
            <path d="M0-15C4.6-9 6 1.2 3.8 10.6L0 8.2-3.8 10.6C-6 1.2-4.6-9 0-15Z" transform={`rotate(${((here.heading * 180) / Math.PI).toFixed(1)}) scale(${wide ? 1.12 : 0.94})`} />
          </g>
          {wide && (
            <>
              <Frame plan={plan} />
              <g className="dy-map-scale" transform={`translate(${plan.w - plan.frame.x - 34 - plan.scale.px} ${plan.h - plan.frame.y - 34})`}>
                <path d={`M0 0H${plan.scale.px}M0-5V5M${plan.scale.px / 2}-3V3M${plan.scale.px}-5V5`} />
                <text x={plan.scale.px / 2} y={-11} textAnchor="middle">
                  {plan.scale.metres} m
                </text>
              </g>
            </>
          )}
        </svg>
      )}

      <div ref={panel} role="dialog" aria-modal="true" aria-label={PAUSE.label} aria-describedby={`${id}said`} tabIndex={-1} className="dy-map-panel" inert={held}>
        <p id={`${id}said`} className="dy-sr">
          {chartLabel(ashore?.place.name ?? spot.name, ashore?.far ?? far, here.heading, found, FLOATS.length, names, !!ashore)}
        </p>
        <Pause view={view} hands={p.hands} prefs={p.prefs} day={p.day} onLook={setLooking} onBack={p.onBack} onQuality={p.onQuality} onMotion={p.onMotion} onSound={p.onSound} onMusic={p.onMusic} onDay={p.onDay} onPrefer={p.onPrefer} foot={!wide && glass}>
          {!wide && lying}
          {!wide && waves}
        </Pause>
        {wide && waves}
        {/* On a big page the wave that is meant has the other side of the chart: its picture, what it came to, and what can be said about it. */}
        {wide && (
          <div ref={wave} className="dy-map-wall">
            <figure>
              <div key={meant} className="dy-paper" data-empty={door || hung ? undefined : "1"} style={{ rotate: `${TILT[meant]}deg` }}>
                {door ? (
                  <Stand boards={boards} />
                ) : hung ? (
                  /* eslint-disable-next-line @next/next/no-img-element */
                  <img src={hung} alt={PICTURE.alt(wall.name, ridden?.score ?? 0)} width={720} height={480} />
                ) : (
                  <p>{PICTURE.none}</p>
                )}
              </div>
              <figcaption>
                <b>{door ? MAP.doors[door].name : wall.name}</b>
                {!door && ridden && ridden.rides > 0 && <span>{scoreText(ridden.score)}</span>}
                {!door && hung && (
                  <a className="dy-map-save" href={hung} download={PICTURE.file(wall.id, ridden?.score ?? 0)}>
                    {PICTURE.save}
                  </a>
                )}
                <span key={told} className="dy-map-lead">
                  {told}
                </span>
              </figcaption>
            </figure>
            {glass}
          </div>
        )}
        {wide && lying}
        <button ref={shut} type="button" className="dy-round dy-map-close" aria-label={onward(view)} dangerouslySetInnerHTML={CLOSE} />
      </div>
      {phone.here && (
        <Phone view={view} day={p.day} stoke={p.stoke} coming={coming} land={p.land} flagged={flags.length > 0} radio={radio} errand={p.errand} leaving={phone.leaving} onClose={() => setHeld(false)} onBack={p.onBack} onWear={p.onWear} onRide={p.onRide} />
      )}
    </div>
  );
}

/** A small house, and two boards against a wall: round 0 0, some ten px across. The small map (minimap.ts) has the same two. */
const DOOR: Readonly<Record<DoorId, string>> = {
  home: "M0-5 5.200-.4H3.500V4.400H-3.500V-.4H-5.200z",
  shop: "M-2.300-5.200C-.6-3-.1-.9-.4 1.300-.6 3-1.200 4.300-1.900 5.100-3 4.500-3.900 3.200-4.100 1.300-4.300-1.100-3.700-3.400-2.300-5.200zM2.700-4.800C4.100-3 4.600-1 4.400 1.200 4.200 3 3.500 4.300 2.400 5 1.500 4.300 1 3 .9 1.300.8-.9 1.300-3 2.700-4.800z",
};

/** Boards against a white wall, as they are painted. */
function Stand({ boards }: { boards: readonly BoardId[] }) {
  const html = useMemo(() => ({ __html: boards.map((b) => boardDrawing(b)).join("") }), [boards]);
  return <div className="dy-stand" aria-hidden="true" dangerouslySetInnerHTML={html} />;
}

/** The edge of the sheet: paper, a line, and the ladder that measures it, a hundred metres to the rung. */
function Frame({ plan }: { plan: ReturnType<typeof planChart> }) {
  const { frame: f, w, h, view } = plan;
  const rung = 100 * view.scale;
  const [zx, zy] = toPage(view, w, h, 0, 0);
  // Every rung stands on a round number of metres from the middle of the island.
  const offX = -(((zx - f.x) % (rung * 2)) + rung * 2) % (rung * 2);
  const offY = -(((zy - f.y) % (rung * 2)) + rung * 2) % (rung * 2);
  // Two thin lines with the ladder between them, a finger's breadth in from the paper.
  const d = 9;
  const line = 0.5;
  const outer = d - 3;
  const inner = d + 3;
  return (
    <g className="dy-map-frame">
      <path className="dy-map-paper" fillRule="evenodd" d={`M0 0H${w}V${h}H0ZM${f.x} ${f.y}V${f.y + f.h}H${f.x + f.w}V${f.y}Z`} />
      <path className="dy-map-rungs" strokeDasharray={`${rung} ${rung}`} strokeDashoffset={offX} d={`M${f.x} ${f.y + d}H${f.x + f.w}M${f.x} ${f.y + f.h - d}H${f.x + f.w}`} />
      <path className="dy-map-rungs" strokeDasharray={`${rung} ${rung}`} strokeDashoffset={offY} d={`M${f.x + d} ${f.y}V${f.y + f.h}M${f.x + f.w - d} ${f.y}V${f.y + f.h}`} />
      <path className="dy-map-gap" fillRule="evenodd" d={`M${f.x} ${f.y}H${f.x + f.w}V${f.y + f.h}H${f.x}ZM${f.x + outer} ${f.y + outer}V${f.y + f.h - outer}H${f.x + f.w - outer}V${f.y + outer}Z`} />
      <rect x={f.x + outer + line} y={f.y + outer + line} width={f.w - 2 * (outer + line)} height={f.h - 2 * (outer + line)} />
      <rect x={f.x + inner + line} y={f.y + inner + line} width={f.w - 2 * (inner + line)} height={f.h - 2 * (inner + line)} />
    </g>
  );
}

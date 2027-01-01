/**
 * His phone: a thin piece of glass that lies on the chart. What the island
 * says about him, what is his, what the sea is going to do, and how it has
 * gone so far. Four pages with a word each, and no more than that.
 *
 *   <PhoneLying ... />   as it lies there, one button: the hour, his money, the newest word
 *   <Phone ... />        picked up: a small dialog of its own, over the chart
 *
 * On a small page it is a row in the drawer, and picked up it is the whole
 * page. What is put on or taken here is put on and taken in the game at
 * once (`handle.wear`, `handle.ride`): he stands there in it behind the
 * chart.
 */
import { useEffect, useEffectEvent, useId, useMemo, useRef, useState, type CSSProperties, type ReactNode } from "react";
import { BOARDS, boardOf, MEASURES } from "../content/boards";
import { BREAKS, breakById } from "../content/breaks";
import { FLOATS as GLASS, MONEY, PHONE, STOKE_LABEL, STOKE_WORDS, clockText, hourText, inTime, kronor, metresText, scoreText, wornName } from "../content/copy";
import { CAST } from "../content/feed";
import { FLOATS } from "../content/floats";
import { CUTS, DYES, WARDROBE, type Item } from "../content/wardrobe";
import type { Land } from "../land/format";
import type { BoardId, DyningHandle, DyningView, HudState, Life, Look, Post, StationId } from "../types";
import type { Coming } from "./forecast";
import { ICON, SHAKA, boardDrawing } from "./glyphs";
import { medalUrl } from "./medal";
import { Radios } from "./settings";
import { trap } from "./trap";

type Tab = keyof typeof PHONE.tabs;
const TABS = ["talk", "bag", "sea", "me"] as const satisfies readonly Tab[];

export type PhoneActs = {
  onWear(part: keyof Look, id: string | null): void;
  onRide(id: BoardId): void;
};
/**
 * The radio in it. What is on the air is asked for once a second and only
 * while somebody looks: a tune ends by itself. `on` is what this phone is
 * tuned to; what is heard may be another set, in the bar.
 */
export type PhoneRadio = {
  on: StationId | null;
  tune(id: StationId | null): void;
  onAir(): ReturnType<DyningHandle["onAir"]>;
};
/** What somebody has asked him for, while he is on it. */
export type Errand = NonNullable<HudState["errand"]>;
export type PhoneProps = PhoneActs & {
  radio: PhoneRadio;
  errand: Errand | null;
  view: DyningView;
  /** The hour when the page was opened, 0..1, and how much the island talks about him, 0..5. */
  day: number;
  stoke: number;
  coming: readonly Coming[] | null;
  land: Land | null;
  /** The chart behind it shows where the posts with a flag are. Left out: it is the small map that shows them, and that is always true. */
  flagged?: boolean;
  leaving: boolean;
  onClose(): void;
  /** The keys that close the whole page close it from here as well. */
  onBack(): void;
};

const byName = new Map(Object.values(CAST).map((c) => [c.name, c]));
const dyeOf = (who: string): string => byName.get(who)?.dye ?? "#37b7b0";
const CLOSE = { __html: ICON.close };
const HANDS = { __html: SHAKA };

// ---------------------------------------------------------------- lying there

export function PhoneLying({ view, day, errand, wide, onOpen }: { view: DyningView; day: number; errand: Errand | null; wide: boolean; onOpen(): void }) {
  const last = view.feed[0];
  return (
    <button type="button" className={wide ? "dy-phone-lying" : "dy-phone-row"} aria-haspopup="dialog" onClick={onOpen}>
      <span className="dy-sr">{PHONE.open}. </span>
      <span className="dy-phone-top">
        <span>{hourText(day)}</span>
        <span>
          {kronor(view.life.money)} {MONEY.unit}
        </span>
      </span>
      {errand ? (
        // What he was on his way to comes before what anybody says about it.
        <span className="dy-phone-last">
          <Face who={errand.who} dye={errand.dye} />
          <span>
            <b>{errand.line}</b>
            {errand.more && `, ${errand.more}`}
          </span>
        </span>
      ) : last ? (
        <span className="dy-phone-last">
          <Face who={last.who} />
          <span>
            <b>{last.who}</b> <br />
            {last.text}
          </span>
        </span>
      ) : (
        <span className="dy-phone-last">
          <span>{PHONE.quiet}</span>
        </span>
      )}
    </button>
  );
}

/** A round picture of somebody, for those who have no picture: their colour, and the letter they begin with. */
function Face({ who, dye }: { who: string; dye?: string }) {
  return (
    <i className="dy-face" style={{ "--dye": dye ?? dyeOf(who) } as CSSProperties} aria-hidden="true">
      {who.replace(/^(Radio|Hotell|Doktor|Fröken|Kapten|Farmor) /, "").slice(0, 1)}
    </i>
  );
}

// ---------------------------------------------------------------- picked up

export function Phone(p: PhoneProps) {
  const { view, leaving } = p;
  const id = useId();
  const [tab, setTab] = useState<Tab>("talk");
  const panel = useRef<HTMLDivElement>(null);
  const page = useRef<HTMLDivElement>(null);
  const close = useEffectEvent(p.onClose);
  const back = useEffectEvent(p.onBack);
  useEffect(() => {
    const el = panel.current;
    if (!el || leaving) return;
    return trap(el, { onClose: () => close(), keys: { m: () => back(), p: () => back() }, first: () => el.querySelector<HTMLElement>("[role=tab][aria-selected=true]") });
  }, [leaving]);
  const turn = (t: Tab): void => {
    setTab(t);
    page.current?.scrollTo(0, 0);
  };
  const walk = (e: React.KeyboardEvent): void => {
    const by = e.key === "ArrowRight" ? 1 : e.key === "ArrowLeft" ? -1 : 0;
    if (!by) return;
    e.preventDefault();
    const t = TABS[(TABS.indexOf(tab) + by + TABS.length) % TABS.length];
    turn(t);
    panel.current?.querySelector<HTMLElement>(`[data-tab=${t}]`)?.focus();
  };

  return (
    <>
      <div className="dy-phone-back" data-leaving={leaving || undefined} onClick={p.onClose} />
      <div ref={panel} role="dialog" aria-modal="true" aria-label={PHONE.label} tabIndex={-1} className="dy-phone" data-leaving={leaving || undefined} inert={leaving}>
        <p className="dy-phone-top" aria-hidden="true">
          <span>{hourText(p.day)}</span>
          <span>
            {kronor(view.life.money)} {MONEY.unit}
          </span>
        </p>
        <h2>{PHONE.titles[tab]}</h2>
        <div ref={page} key={tab} role="tabpanel" id={`${id}page`} aria-labelledby={id + tab} className="dy-phone-page" data-of={tab} tabIndex={tab === "bag" ? -1 : 0}>
          {tab === "talk" && (
            <>
              {p.errand && <Wanted errand={p.errand} />}
              <Radio radio={p.radio} music={view.music} />
              <Talk feed={view.feed} />
            </>
          )}
          {tab === "bag" && <Bag life={view.life} onWear={p.onWear} onRide={p.onRide} />}
          {tab === "sea" && <Sea coming={p.coming} />}
          {tab === "me" && <Me view={view} stoke={p.stoke} land={p.land} flagged={p.flagged} />}
        </div>
        <div role="tablist" aria-label={PHONE.label} className="dy-phone-tabs" onKeyDown={walk}>
          {TABS.map((t) => (
            <button key={t} type="button" role="tab" id={id + t} data-tab={t} aria-selected={t === tab} aria-controls={t === tab ? `${id}page` : undefined} tabIndex={t === tab ? 0 : -1} onClick={() => turn(t)}>
              {PHONE.tabs[t]}
            </button>
          ))}
        </div>
        <button type="button" className="dy-round dy-phone-close" aria-label={PHONE.close} onClick={p.onClose} dangerouslySetInnerHTML={CLOSE} />
      </div>
    </>
  );
}

const STATIONS = ["surf", "kvall", "natt"] as const satisfies readonly StationId[];

/** Who asked, for what, how it stands, and the words it was asked in. */
function Wanted({ errand }: { errand: Errand }) {
  return (
    <div className="dy-wanted">
      <Face who={errand.who} dye={errand.dye} />
      <p>
        <b>{errand.line}</b>
        {errand.more && `, ${errand.more}`}
      </p>
      {errand.told && (
        <p>
          {errand.who && `${errand.who}: `}
          {errand.told}
        </p>
      )}
    </div>
  );
}

/** One row: which station, if any, and what they are playing. */
function Radio({ radio, music }: { radio: PhoneRadio; music: boolean }) {
  const name = useId();
  const [air, setAir] = useState(() => radio.onAir());
  const listen = useEffectEvent(() => setAir(radio.onAir()));
  useEffect(() => {
    const wait = window.setInterval(() => listen(), 1000);
    return () => window.clearInterval(wait);
  }, []);
  const { on } = radio;
  // It takes a moment to warm up, and a louder set near by has the floor: then there is nothing to say about this one.
  const now = on && air?.station === on ? PHONE.onAir(air.tune) : "";
  return (
    <div className="dy-radio">
      <Radios label={PHONE.radio} className="dy-choice dy-pick">
        {[null, ...STATIONS].map((id) => (
          <label key={id ?? ""}>
            <input type="radio" name={name} checked={id === on} onChange={() => radio.tune(id)} />
            <span>{id ? PHONE.stations[id] : PHONE.silent}</span>
          </label>
        ))}
      </Radios>
      <p className="dy-phone-small">{music ? now : PHONE.noMusic}</p>
    </div>
  );
}

function Talk({ feed }: { feed: readonly Post[] }) {
  if (!feed.length) return <p className="dy-phone-quiet">{PHONE.quiet}</p>;
  return (
    <ol className="dy-posts">
      {feed.map((q) => (
        <li key={q.id}>
          <Face who={q.who} />
          <p>
            <b>{q.who}</b>
            <time>{hourText(q.day)}</time>
          </p>
          <p>{q.text}</p>
          <p aria-label={PHONE.hearts(q.hearts)}>
            <svg viewBox="0 0 16 16" aria-hidden="true">
              <path d="M8 13.4C3.6 10.2 2.2 8 2.2 6A3 3 0 0 1 8 4.7 3 3 0 0 1 13.800 6c0 2-1.4 4.2-5.800 7.400z" />
            </svg>
            {q.hearts}
          </p>
        </li>
      ))}
    </ol>
  );
}

/** One of several, each a word: what he has on in one place. */
function Pick({ label, value, options, onPick }: { label: string; value: string | null; options: readonly { id: string | null; name: string; price: number; can: boolean }[]; onPick(id: string | null): void }) {
  const name = useId();
  return (
    <Radios label={label} className="dy-choice dy-pick">
      {options.map((o) => (
        <label key={o.id ?? ""} data-short={!o.can || undefined}>
          <input type="radio" name={name} checked={o.id === value} disabled={!o.can} onChange={() => onPick(o.id)} />
          <span>
            {o.name}
            {o.price > 0 && <small> {PHONE.cost(o.price)}</small>}
          </span>
        </label>
      ))}
    </Radios>
  );
}

const PARTS = ["top", "legs", "feet", "head", "eyes"] as const satisfies readonly (keyof Look)[];
/** Nobody goes without trousers. */
const NEEDS: ReadonlySet<keyof Look> = new Set(["legs"]);

function Bag({ life, onWear, onRide }: { life: Life } & PhoneActs) {
  const group = useId();
  const now = boardOf(life.board);
  const mine = BOARDS.filter((b) => life.boards.includes(b.id));
  const has = (i: Item): boolean => i.price === 0 || life.owns.includes(i.id);
  return (
    <>
      <h3>{PHONE.boards}</h3>
      <div role="radiogroup" aria-label={PHONE.boards} className="dy-planks">
        {mine.map((b) => (
          <label key={b.id}>
            <input type="radio" name={group} checked={b.id === now.id} onChange={() => onRide(b.id)} aria-label={`${b.name}. ${b.line}`} />
            <Plank id={b.id} />
            <span>{b.name}</span>
          </label>
        ))}
      </div>
      <p className="dy-phone-line">{now.line}</p>
      <dl className="dy-bars">
        {MEASURES.map((m) => (
          <div key={m.key}>
            <dt>{m.name}</dt>
            <dd style={{ "--v": now[m.key] / 10 } as CSSProperties} aria-label={`${now[m.key]} / 10`} />
          </div>
        ))}
      </dl>
      <p className="dy-phone-small">{PHONE.more(BOARDS.length - mine.length)}</p>
      <h3>{PHONE.clothes}</h3>
      {PARTS.map((part) => {
        const owned = WARDROBE.filter((i) => i.part === part && has(i)).map((i) => ({ id: i.id as string | null, name: i.name, price: 0, can: true }));
        const all = NEEDS.has(part) ? owned : [{ id: null, name: wornName(null), price: 0, can: true }, ...owned];
        return all.length > 1 ? <Pick key={part} label={PHONE.parts[part]} value={life.wears[part]} options={all} onPick={(v) => onWear(part, v)} /> : null;
      })}
      <Pick
        label={PHONE.parts.hair}
        value={life.wears.hair}
        options={CUTS.map((i) => ({ id: i.id, name: i.name, price: has(i) ? 0 : i.price, can: has(i) || life.money >= i.price }))}
        onPick={(v) => v && onWear("hair", v)}
      />
      <Radios label={PHONE.parts.dye} className="dy-choice dy-pick dy-dyes">
        {DYES.map((d) => (
          <label key={d.hex}>
            <input type="radio" name={`${group}dye`} checked={life.wears.dye === d.hex} onChange={() => onWear("dye", d.hex)} aria-label={d.name} />
            <span style={{ "--dye": d.hex } as CSSProperties} />
          </label>
        ))}
      </Radios>
      <p className="dy-phone-small">{PHONE.shopClothes}</p>
    </>
  );
}

function Plank({ id }: { id: BoardId }) {
  const html = useMemo(() => ({ __html: boardDrawing(id) }), [id]);
  return <i aria-hidden="true" dangerouslySetInnerHTML={html} />;
}

/** So much of what is coming is on the page, s: eight waves, as a rule. */
const SPAN = 104;
/** What a wave is drawn with behind its crest and before it, px. */
const BACK = 5;
const FRONT = 15;
/** Where one that comes in so many seconds is drawn: the first and the last of them are on the page from their backs to their feet. */
const along = (seconds: number, w: number): number => BACK + (seconds / SPAN) * (w - BACK - FRONT);

/** The train, seen from the side: each line of it where it is in time, and as high as it is. */
function train(waves: readonly { seconds: number; height: number }[], tall: number, w: number, h: number): string {
  let d = `M0 ${h}`;
  for (const v of waves) {
    if (v.seconds > SPAN) continue;
    const x = along(v.seconds, w);
    const y = h - (v.height / tall) * (h - 4);
    // Up the back of it slowly and down the front in a hurry: they come from the right.
    d += `L${(x - BACK).toFixed(1)} ${h}C${(x - 3).toFixed(1)} ${h - 1} ${(x - 2.6).toFixed(1)} ${y.toFixed(1)} ${x.toFixed(1)} ${y.toFixed(1)}C${(x + 3).toFixed(1)} ${y.toFixed(1)} ${(x + 6).toFixed(1)} ${h - 2} ${(x + FRONT).toFixed(1)} ${h}`;
  }
  return `${d}L${w} ${h}`;
}

export function Sea({ coming }: { coming: readonly Coming[] | null }) {
  if (!coming) return <p className="dy-phone-quiet">{PHONE.quiet}</p>;
  return (
    <>
      <ul className="dy-coming">
        {coming.map((c) => {
          const tall = Math.max(...c.waves.map((w) => w.height), c.big.height);
          return (
            <li key={c.id}>
              <p>
                <b>{breakById(c.id).name}</b>
                <span>
                  {PHONE.size(c.big.height)} <em>{inTime(c.big.seconds)}</em>
                </span>
              </p>
              <svg viewBox="0 0 300 44" preserveAspectRatio="none" aria-hidden="true">
                <path d={train(c.waves, tall, 300, 43)} />
                {c.big.seconds <= SPAN && <circle cx={along(c.big.seconds, 300)} cy="3.5" r="3" />}
              </svg>
            </li>
          );
        })}
      </ul>
      <p className="dy-phone-small">{PHONE.train}</p>
    </>
  );
}

function Me({ view, stoke, land, flagged = false }: { view: DyningView; stoke: number; land: Land | null; flagged?: boolean }) {
  const { life, save } = view;
  const runs = Object.entries(life.routes).flatMap(([id, r]) => (r && r.runs > 0 ? [{ id, r }] : []));
  const nameOf = (id: string): string => land?.routes.find((r) => r.id === id)?.name ?? `${id[0]?.toUpperCase() ?? ""}${id.slice(1)}`;
  const level = Math.max(0, Math.min(5, stoke));
  return (
    <>
      <p className="dy-phone-sum">
        {kronor(life.money)} <small>{MONEY.unit}</small>
      </p>
      <p className="dy-phone-small">{PHONE.earned(life.earned)}</p>
      <p className="dy-stoke" data-of="phone" role="img" aria-label={STOKE_LABEL(level)}>
        {Array.from({ length: 5 }, (_, i) => (
          <i key={i} data-on={i < level || undefined} dangerouslySetInnerHTML={HANDS} />
        ))}
        <span>{STOKE_WORDS[level].pays}</span>
      </p>
      <h3>{PHONE.waves}</h3>
      <ul className="dy-facts-list">
        {BREAKS.map((b) => {
          const r = save.breaks[b.id];
          return (
            <Row key={b.id} name={b.name} note={r && r.rides > 0 ? PHONE.runs(r.rides) : ""}>
              {r && r.rides > 0 ? <b>{scoreText(r.score)}</b> : <i>{PHONE.unridden}</i>}
              {r && r.rides > 0 && <small>{metresText(r.height)} m</small>}
            </Row>
          );
        })}
      </ul>
      <h3>{PHONE.routes}</h3>
      {runs.length ? (
        <ul className="dy-facts-list">
          {runs.map(({ id, r }) => (
            <Row key={id} name={nameOf(id)} note={PHONE.runs(r.runs)}>
              {/* Struck a moment ago in this very page: there is nothing to fetch and nothing to optimise. */}
              {/* eslint-disable-next-line @next/next/no-img-element */}
              {r.medal && <img src={medalUrl(r.medal)} alt={r.medal} width={28} height={28} />}
              <b>{clockText(r.best)}</b>
            </Row>
          ))}
        </ul>
      ) : (
        <p className="dy-phone-line">{PHONE.noRoutes}</p>
      )}
      {/* Whoever has rung one bell does not know how many there are. */}
      {land && runs.length > 0 && <p className="dy-phone-small">{PHONE.moreRoutes(land.routes.filter((r) => !life.routes[r.id]?.runs).length, flagged)}</p>}
      <h3>{PHONE.found}</h3>
      <ul className="dy-facts-list">
        <Row name={GLASS.name}>
          <b>{GLASS.count(save.floats.length, FLOATS.length)}</b>
        </Row>
        <Row name={PHONE.places(save.places.length)} />
      </ul>
    </>
  );
}

function Row({ name, note, children }: { name: string; note?: string; children?: ReactNode }) {
  return (
    <li>
      <span>
        {name}
        {note && <small>{note}</small>}
      </span>
      {children}
    </li>
  );
}

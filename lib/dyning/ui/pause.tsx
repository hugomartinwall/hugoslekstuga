/**
 * What stands beside the chart when the game is held: the way back into
 * it, the few things that can be set, and the way out. On a big page it
 * is a column on the open sea; on a phone it is the drawer under the chart
 * (chart.tsx has the page, dyning.css says which).
 *
 * The hour of the day is the one setting worth playing with, so it is not
 * put away with the plain ones.
 */
import Link from "next/link";
import { useEffect, useId, useRef, useState, type ReactNode } from "react";
import { CREDITS, HOUSE, LEGEND, LEGEND_PARTS, PAUSE, SETTINGS, mirrored, type HintHands } from "../content/copy";
import type { HandsPrefs } from "../input/controls";
import type { DyningView } from "../types";
import { keyLegend } from "./glyphs";
import { Choice, Hour } from "./settings";

/** As the panel says it. */
export type MotionWord = "auto" | "full" | "calm";

export type PauseActs = {
  onBack(): void;
  onQuality(q: DyningView["quality"]): void;
  onMotion(m: DyningView["motion"]): void;
  onSound(on: boolean): void;
  onMusic(on: boolean): void;
  onDay(day: number): void;
  onPrefer(p: HandsPrefs): void;
};

export type PauseProps = PauseActs & {
  view: DyningView;
  hands: HintHands;
  prefs: HandsPrefs;
  /** The hour when it was paused, 0..1. */
  day: number;
  /** He holds the sun: everything else steps out of the way of the view. */
  onLook(on: boolean): void;
  /** The four waves as a list, where the chart is too small to be pressed. */
  children?: ReactNode;
  /** And what he has found, at the end of it. */
  foot?: ReactNode;
};

const PICTURES = (["auto", "low", "medium", "high"] as const).map((k) => [k, SETTINGS.pictures[k]] as const);
const MOTIONS = (["auto", "full", "calm"] as const).map((k) => [k, SETTINGS.motions[k]] as const);
const SWITCH = [
  ["on", SETTINGS.on],
  ["off", SETTINGS.off],
] as const;
const HANDS = (["keys", "pad", "touch"] as const).map((k) => [k, LEGEND[k].title] as const);
const RUNS = (["hold", "latch"] as const).map((k) => [k, SETTINGS.runs[k]] as const);
const STICKS = (["left", "right"] as const).map((k) => [k, SETTINGS.sticks[k]] as const);
const SENSES = (["slow", "even", "quick"] as const).map((k) => [k, SETTINGS.senses[k]] as const);
const FLIPS = (["up", "down"] as const).map((k) => [k, SETTINGS.flips[k]] as const);
/** How far the view turns for the same hand, in three words. */
const SENSE = { slow: 0.6, even: 1, quick: 1.7 } as const;
const senseWord = (v: number): keyof typeof SENSE => (v < 0.8 ? "slow" : v > 1.3 ? "quick" : "even");

/** The game keeps motion as "on" (all of it) and "off" (as little as will do). */
const motionWord = (m: DyningView["motion"]): MotionWord => (m === "auto" ? "auto" : m === "on" ? "full" : "calm");
const motionPref = (w: MotionWord): DyningView["motion"] => (w === "auto" ? "auto" : w === "full" ? "on" : "off");

/** Where the way back leads: he may be in a street. */
export const onward = (view: DyningView): string => (view.mode === "foot" ? PAUSE.on : PAUSE.back);

export function Pause(p: PauseProps) {
  const [legend, setLegend] = useState<HintHands>(p.hands);
  const [open, setOpen] = useState<"controls" | "credits" | null>(null);
  const id = useId();
  // What is unfolded is looked at: it comes up into the page as far as there is room for it.
  const side = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const el = side.current;
    if (el && open) el.querySelector(".dy-fold")?.scrollIntoView({ block: "nearest", behavior: el.closest("[data-calm]") ? "auto" : "smooth" });
  }, [open]);
  const fold = (what: "controls" | "credits", word: string): ReactNode => (
    <button type="button" aria-expanded={open === what} aria-controls={open === what ? id + what : undefined} onClick={() => setOpen((v) => (v === what ? null : what))}>
      {word}
    </button>
  );

  return (
    <div ref={side} className="dy-side">
      {/* While the picture is being made again there is nothing to go back to: a press is remembered, and the sun beside it says that it was heard. */}
      <button type="button" className="dy-go" data-waits={p.view.mending || undefined} onClick={p.onBack}>
        <i className="dy-mark" aria-hidden="true" />
        <span aria-live="polite">{p.view.mending ? PAUSE.moment : onward(p.view)}</span>
      </button>

      {p.children}

      <div className="dy-sets">
        <Choice label={SETTINGS.sound} value={p.view.muted ? "off" : "on"} options={SWITCH} onChange={(v) => p.onSound(v === "on")} />
        <Choice label={SETTINGS.music} value={p.view.music ? "on" : "off"} options={SWITCH} onChange={(v) => p.onMusic(v === "on")} />
      </div>
      <Hour day={p.day} onChange={p.onDay} onLook={p.onLook} />
      <div className="dy-sets">
        <Choice label={SETTINGS.picture} value={p.view.quality} options={PICTURES} onChange={p.onQuality} />
        <Choice label={SETTINGS.motion} value={motionWord(p.view.motion)} options={MOTIONS} onChange={(w) => p.onMotion(motionPref(w))} />
      </div>

      <div className="dy-folds">
        {fold("controls", SETTINGS.controls)}
        {fold("credits", open === "credits" ? CREDITS.close : CREDITS.open)}
      </div>
      {open === "controls" && (
        <div id={`${id}controls`} className="dy-fold">
          <Choice long label={SETTINGS.whose} value={legend} options={HANDS} onChange={(h) => setLegend(h)} />
          {legend === "keys" && <Choice label={SETTINGS.run} value={p.prefs.latch ? "latch" : "hold"} options={RUNS} onChange={(v) => p.onPrefer({ ...p.prefs, latch: v === "latch" })} />}
          {legend === "touch" && <Choice label={SETTINGS.stick} value={p.prefs.lefty ? "right" : "left"} options={STICKS} onChange={(v) => p.onPrefer({ ...p.prefs, lefty: v === "right" })} />}
          <Choice label={SETTINGS.sense} value={senseWord(p.prefs.sense)} options={SENSES} onChange={(v) => p.onPrefer({ ...p.prefs, sense: SENSE[v] })} />
          <Choice label={SETTINGS.flip} value={p.prefs.flip ? "down" : "up"} options={FLIPS} onChange={(v) => p.onPrefer({ ...p.prefs, flip: v === "down" })} />
          {/* The life he is living now comes first. */}
          {(p.view.mode === "foot" ? (["land", "sea", "both"] as const) : (["sea", "land", "both"] as const)).map((on) => {
            const rows = LEGEND[legend].rows.filter((r) => r.on === on);
            return rows.length ? (
              <div key={legend + on}>
                <h3 className="dy-legend-on">{LEGEND_PARTS[on]}</h3>
                <dl className="dy-legend" data-wide={rows.some((r) => r.keys.length > 3) || undefined}>
                  {rows.map((r) => (
                    <div key={r.does}>
                      <dt dangerouslySetInnerHTML={{ __html: r.keys.map((k) => keyLegend(k, legend === "pad")).join("") }} />
                      <dd>{legend === "touch" && p.prefs.lefty ? mirrored(r.does) : r.does}</dd>
                    </div>
                  ))}
                </dl>
              </div>
            ) : null;
          })}
        </div>
      )}
      {open === "credits" && (
        <div id={`${id}credits`} className="dy-fold dy-credits">
          {CREDITS.lines.map((l) => (
            <p key={l}>{l}</p>
          ))}
          <p className="dy-credits-lists">
            {CREDITS.lists.map((l) => (
              <a key={l.href} href={l.href} target="_blank" rel="noreferrer">
                {l.name}
              </a>
            ))}
          </p>
        </div>
      )}

      {p.foot}

      <Link className="dy-leave" href={HOUSE}>
        {PAUSE.leave}
      </Link>
    </div>
  );
}

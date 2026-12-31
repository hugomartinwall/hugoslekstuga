/**
 * What stands beside the chart when the game is held: the way back to the
 * water, the few things that can be set, and the way out. On a big page it
 * is a column on the open sea; on a phone it is the drawer under the chart
 * (chart.tsx has the page, dyning.css says which).
 *
 * The hour of the day is the one setting worth playing with, so it is not
 * put away with the plain ones.
 */
import Link from "next/link";
import { useEffect, useId, useRef, useState, type ReactNode } from "react";
import { CREDITS, HOUSE, LEGEND, PAUSE, SETTINGS, type HintHands } from "../content/copy";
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
};

export type PauseProps = PauseActs & {
  view: DyningView;
  hands: HintHands;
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

/** The game keeps motion as "on" (all of it) and "off" (as little as will do). */
const motionWord = (m: DyningView["motion"]): MotionWord => (m === "auto" ? "auto" : m === "on" ? "full" : "calm");
const motionPref = (w: MotionWord): DyningView["motion"] => (w === "auto" ? "auto" : w === "full" ? "on" : "off");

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
      <button type="button" className="dy-go" onClick={p.onBack}>
        <i className="dy-mark" aria-hidden="true" />
        {PAUSE.back}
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
          <dl key={legend} className="dy-legend">
            {LEGEND[legend].rows.map((r) => (
              <div key={r.does}>
                <dt dangerouslySetInnerHTML={{ __html: r.keys.map((k) => keyLegend(k, legend === "pad")).join("") }} />
                <dd>{r.does}</dd>
              </div>
            ))}
          </dl>
        </div>
      )}
      {open === "credits" && (
        <div id={`${id}credits`} className="dy-fold dy-credits">
          {CREDITS.lines.map((l) => (
            <p key={l}>{l}</p>
          ))}
          <p>
            <a href={CREDITS.href} target="_blank" rel="noreferrer">
              {CREDITS.all}
            </a>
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

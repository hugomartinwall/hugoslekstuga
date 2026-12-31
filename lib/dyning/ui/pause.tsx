/**
 * Paused: the water stands still behind one soft veil, and there are four
 * ways to go. The hour of the day is under them, because it is the one
 * setting worth playing with; the plain ones stand beside.
 */
import Link from "next/link";
import { useEffect, useEffectEvent, useRef, useState } from "react";
import { CREDITS, LEGEND, HOUSE, PAUSE, SETTINGS, type HintHands } from "../content/copy";
import type { DyningView } from "../types";
import { keyLegend } from "./glyphs";
import { Choice, Hour } from "./settings";
import { trap } from "./trap";

/** As the panel says it. */
export type MotionWord = "auto" | "full" | "calm";

export type PauseProps = {
  view: DyningView;
  hands: HintHands;
  /** The hour when it was paused, 0..1. */
  day: number;
  /** What the nearest break is called. */
  near: string;
  leaving: boolean;
  onBack(): void;
  onMap(): void;
  onNear(): void;
  onQuality(q: DyningView["quality"]): void;
  onMotion(m: DyningView["motion"]): void;
  onSound(on: boolean): void;
  onMusic(on: boolean): void;
  onDay(day: number): void;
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
  const panel = useRef<HTMLDivElement>(null);
  const acts = useRef<HTMLUListElement>(null);
  const mark = useRef<HTMLElement>(null);
  const [looking, setLooking] = useState(false);
  const [legend, setLegend] = useState<HintHands>(p.hands);
  const [credits, setCredits] = useState(false);

  const back = useEffectEvent(p.onBack);
  const map = useEffectEvent(p.onMap);
  const { leaving } = p;
  useEffect(() => {
    const el = panel.current;
    if (!el || leaving) return;
    return trap(el, { onClose: () => back(), keys: { p: () => back(), m: () => map() }, first: () => acts.current?.querySelector("button") ?? null });
  }, [leaving]);

  /** The little sun goes to the line that is meant. */
  const point = (to: EventTarget | null): void => {
    const line = to instanceof Element ? to.closest("li") : null;
    if (line && mark.current) mark.current.style.transform = `translateY(${line.offsetTop + line.offsetHeight / 2}px)`;
  };
  const walk = (e: React.KeyboardEvent): void => {
    const by = e.key === "ArrowDown" ? 1 : e.key === "ArrowUp" ? -1 : 0;
    if (!by) return;
    e.preventDefault();
    const all = [...(acts.current?.querySelectorAll<HTMLElement>("button,a") ?? [])];
    all[(all.indexOf(document.activeElement as HTMLElement) + by + all.length) % all.length]?.focus();
  };

  return (
    <div className="dy-pause" data-looking={looking || undefined} data-leaving={leaving || undefined} inert={leaving}>
      <div className="dy-pause-veil" />
      <div ref={panel} role="dialog" aria-modal="true" aria-label={PAUSE.label} tabIndex={-1} className="dy-panel">
        <div className="dy-pause-grid">
          <ul ref={acts} className="dy-acts" onFocus={(e) => point(e.target)} onPointerOver={(e) => point(e.target)} onKeyDown={walk}>
            <i ref={mark} className="dy-mark" aria-hidden="true" />
            <li>
              <button type="button" onClick={p.onBack}>
                {PAUSE.back}
              </button>
            </li>
            <li>
              <button type="button" onClick={p.onMap}>
                {PAUSE.map}
              </button>
            </li>
            <li>
              <button type="button" onClick={p.onNear}>
                {PAUSE.near}
                <small>{p.near}</small>
              </button>
            </li>
            <li>
              <Link href={HOUSE}>{PAUSE.leave}</Link>
            </li>
          </ul>

          <Hour day={p.day} onChange={p.onDay} onLook={setLooking} />

          <div className="dy-sets">
            <Choice label={SETTINGS.picture} value={p.view.quality} options={PICTURES} onChange={p.onQuality} />
            <Choice label={SETTINGS.motion} value={motionWord(p.view.motion)} options={MOTIONS} onChange={(w) => p.onMotion(motionPref(w))} />
            <Choice label={SETTINGS.sound} value={p.view.muted ? "off" : "on"} options={SWITCH} onChange={(v) => p.onSound(v === "on")} />
            <Choice label={SETTINGS.music} value={p.view.music ? "on" : "off"} options={SWITCH} onChange={(v) => p.onMusic(v === "on")} />
            <Choice long label={SETTINGS.controls} value={legend} options={HANDS} onChange={(h) => setLegend(h)} />
            <dl key={legend} className="dy-legend">
              {LEGEND[legend].rows.map((r) => (
                <div key={r.does}>
                  <dt dangerouslySetInnerHTML={{ __html: r.keys.map((k) => keyLegend(k, legend === "pad")).join("") }} />
                  <dd>{r.does}</dd>
                </div>
              ))}
            </dl>
          </div>

          <div className="dy-credits">
            <button type="button" aria-expanded={credits} onClick={() => setCredits((v) => !v)}>
              {credits ? CREDITS.close : CREDITS.open}
            </button>
            {credits && (
              <div>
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
          </div>
        </div>
      </div>
    </div>
  );
}

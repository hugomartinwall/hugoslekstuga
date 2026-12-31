/**
 * The two kinds of setting there are: a row of words where one is chosen,
 * and the hour of the day.
 */
import { useId, useRef, useState, type ReactNode } from "react";
import { SETTINGS, hourText, hourWord } from "../content/copy";

/**
 * Some radios, and in front of them what they are about. Not a fieldset:
 * Safari lays the legend of one out by itself, whatever the styles say, and
 * every row gets a line more.
 */
export function Radios({ label, className, long, children }: { label: string; className: string; long?: boolean; children: ReactNode }) {
  const id = useId();
  return (
    <div role="radiogroup" aria-labelledby={id} className={className} data-long={long || undefined}>
      <p id={id}>{label}</p>
      <div>{children}</div>
    </div>
  );
}

export type ChoiceProps<T extends string> = {
  label: string;
  value: T;
  options: readonly (readonly [T, string])[];
  onChange(v: T): void;
  /** Long words: on a narrow page they take a line of their own. */
  long?: boolean;
};

export function Choice<T extends string>({ label, value, options, onChange, long }: ChoiceProps<T>) {
  const name = useId();
  return (
    <Radios label={label} className="dy-choice" long={long}>
      {options.map(([v, word]) => (
        <label key={v}>
          <input type="radio" name={name} value={v} checked={v === value} onChange={() => onChange(v)} />
          <span>{word}</span>
        </label>
      ))}
    </Radios>
  );
}

/** From the last of the night to midnight, in minutes. */
const FROM = 285;
const TO = 1440;
/** The sun is up between these, as a share of the day (see types.ts). */
const RISE = 0.25;
const SET = 0.77;

/** How high the lamp of the moment stands, 0 at the horizon: the sun by day, and by night the moon, which does not trouble to go as far. */
function height(day: number): number {
  if (day >= RISE && day <= SET) return Math.sin((Math.PI * (day - RISE)) / (SET - RISE));
  const night = (day > SET ? day - SET : day + 1 - SET) / (1 - SET + RISE);
  return 0.62 * Math.sin(Math.PI * night);
}

/**
 * The hour, as a strip of sky with its lamp in it. Whoever moves it moves
 * the real sun behind the panel, so while it is held the page gets out of
 * the way (`onLook`).
 */
export function Hour({ day, onChange, onLook }: { day: number; onChange(day: number): void; onLook(on: boolean): void }) {
  // Past midnight there is no more strip: it stands at its end.
  const [at, setAt] = useState(() => Math.max(FROM, Math.min(TO, day * 1440 < FROM ? TO : Math.round(day * 1440))));
  const held = useRef(false);
  const now = at / 1440;
  const move = (minutes: number): void => {
    const m = Math.max(FROM, Math.min(TO, Math.round(minutes)));
    setAt(m);
    // Midnight is where the day begins again.
    onChange(m >= 1440 ? 0.9999 : m / 1440);
  };
  const look = (on: boolean): void => {
    if (held.current === on) return;
    held.current = on;
    onLook(on);
  };
  const night = now > SET + 0.035 || now < RISE - 0.03 ? 1 : now > SET - 0.01 ? (now - SET + 0.01) / 0.045 : now < RISE + 0.01 ? (RISE + 0.01 - now) / 0.04 : 0;
  const up = height(now);
  return (
    <div className="dy-hour">
      <div className="dy-hour-words" aria-hidden="true">
        <span>{hourWord(now)}</span>
        <span>{hourText(now)}</span>
      </div>
      <div
        className="dy-sky"
        style={{ "--at": ((at - FROM) / (TO - FROM)).toFixed(4), "--up": up.toFixed(3), "--night": night.toFixed(3), "--low": (night > 0 ? 0 : Math.max(0, 1 - up * 1.8)).toFixed(3) } as React.CSSProperties}
      >
        <i className="dy-lamp" />
        <i className="dy-sky-sea" />
        <input
          type="range"
          min={FROM}
          max={TO}
          value={at}
          aria-label={SETTINGS.hour}
          aria-valuetext={`${hourWord(now)}, ${hourText(now)}`}
          onChange={(e) => move(Number(e.target.value))}
          onKeyDown={(e) => {
            const by = { ArrowLeft: -15, ArrowDown: -15, ArrowRight: 15, ArrowUp: 15, PageDown: -60, PageUp: 60 }[e.key];
            if (by === undefined) return;
            e.preventDefault();
            look(true);
            move(at + by);
          }}
          onKeyUp={() => look(false)}
          onPointerDown={() => look(true)}
          onPointerUp={() => look(false)}
          onPointerCancel={() => look(false)}
          onBlur={() => look(false)}
        />
      </div>
    </div>
  );
}

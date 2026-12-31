/**
 * How many dots can this machine fill?
 *
 * When the picture moves too slowly the engine draws fewer dots. But a machine
 * can be slow for another reason: a phone with little battery left shows thirty
 * pictures a second whatever it is given, and then fewer dots only make an ugly
 * picture. So the first step is a question: far fewer dots, for a second. If
 * that did not help, they all come back and the matter is closed. If it did,
 * the dots come back one step at a time until it is slow again.
 */

/** Dots per side, as a share of what the window deserves. */
const STEPS = [1, 0.86, 0.73, 0.61, 0.5] as const;
/** Milliseconds between two pictures: from here on it stutters, and below here all is well. */
const SLOW = 22;
const FINE = 18.5;
/** What to look at before anything is decided: so many pictures, or so many
 *  milliseconds of them if they are few. After a change, those to forget. */
const LOOK = 40;
const LONG = 1400;
const FORGET = 6;
/** One picture that took this long is a hiccup. Two in a row are a slow machine. */
const HICCUP = 200;
/** And this long means that the tab was away. */
const AWAY = 2500;

export function createGovernor() {
  let step = 0;
  let state: "free" | "asking" | "climbing" | "resting" | "trying" | "closed" = "free";
  let sum = 0;
  let n = 0;
  let before = 0;
  let slowFor = 0;
  let fineFor = 0;
  let patience = 12;
  let hiccup = false;

  const to = (s: number, next: typeof state): boolean => {
    const changed = s !== step;
    step = s;
    state = next;
    slowFor = fineFor = 0;
    n = before > HICCUP ? -1 : -FORGET;
    sum = 0;
    return changed;
  };

  return {
    get scale(): number {
      return STEPS[step];
    },
    /** This picture came `ms` after the last one. True when the scale has changed. */
    frame(ms: number): boolean {
      if (state === "closed" || ms > AWAY) return false;
      const again = hiccup;
      hiccup = ms > HICCUP;
      if (hiccup && !again) return false;
      if (++n <= 0) return false;
      sum += ms;
      if (n < LOOK && sum < LONG) return false;
      const mean = sum / n;
      sum = n = 0;
      const slow = mean > SLOW;
      const fine = mean < FINE;
      slowFor = slow ? slowFor + 1 : 0;
      fineFor = fine ? fineFor + 1 : 0;
      switch (state) {
        case "free":
          if (slowFor < 2) return false;
          before = mean;
          return to(3, "asking");
        case "asking":
          if (mean > before * 0.85) return to(0, "closed");
          return slow ? to(4, "resting") : to(2, "climbing");
        case "climbing":
          if (slow) return to(step + 1, "resting");
          return step > 1 && fine ? to(step - 1, "climbing") : to(step, "resting");
        case "trying":
          if (!slow) return to(step, "resting");
          patience *= 3;
          return to(step + 1, "resting");
        case "resting":
          if (slowFor > 1 && step < STEPS.length - 1) return to(step + 1, "resting");
          return fineFor > patience && step > 0 ? to(step - 1, "trying") : false;
      }
    },
  };
}

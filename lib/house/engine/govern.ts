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
/** Pictures to look at before anything is decided, and after a change those to forget. */
const LOOK = 40;
const FORGET = 6;

export function createGovernor() {
  let step = 0;
  let state: "free" | "asking" | "climbing" | "resting" | "trying" | "closed" = "free";
  let sum = 0;
  let n = -FORGET;
  let before = 0;
  let slowFor = 0;
  let fineFor = 0;
  let patience = 12;

  const to = (s: number, next: typeof state): boolean => {
    const changed = s !== step;
    step = s;
    state = next;
    slowFor = fineFor = 0;
    n = -FORGET;
    sum = 0;
    return changed;
  };

  return {
    get scale(): number {
      return STEPS[step];
    },
    /** This picture came `ms` after the last one. True when the scale has changed. */
    frame(ms: number): boolean {
      if (state === "closed" || ms > 200) return false; // nothing to do, or the tab was away
      if (++n <= 0) return false;
      sum += ms;
      if (n < LOOK) return false;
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

import { useEffect, useState } from "react";

/**
 * A panel is in the page a moment longer than it is in the game, so that
 * it can leave and not just be gone. `here`: draw it; `leaving`: it is on
 * its way out, and nothing in it answers any more.
 */
export function useLinger(on: boolean, ms: number): { here: boolean; leaving: boolean } {
  const [was, setWas] = useState(on);
  if (on && !was) setWas(true);
  useEffect(() => {
    if (on || !was) return;
    const t = window.setTimeout(() => setWas(false), ms);
    return () => window.clearTimeout(t);
  }, [on, was, ms]);
  return { here: on || was, leaving: !on && was };
}

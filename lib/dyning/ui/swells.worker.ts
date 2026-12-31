/** The drawn sea, off the page's thread: see ui/swells-run.ts. The first message brings the canvas. */
import { runSwells, type Runner, type SwellsMessage } from "./swells-run";

let runner: Runner | null = null;
const page = self as unknown as { postMessage(m: unknown): void; onmessage: ((e: MessageEvent) => void) | null };

page.onmessage = (e: MessageEvent<{ canvas?: OffscreenCanvas } | SwellsMessage>) => {
  const m = e.data;
  if ("canvas" in m && m.canvas) runner = runSwells(m.canvas, (what) => page.postMessage(what));
  else if ("k" in m) runner?.tell(m);
};

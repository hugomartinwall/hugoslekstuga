/**
 * Whether the visitor asked to hear the house. Every visit starts silent,
 * and nothing is remembered: sound is something one asks for. It lives
 * outside React because the key that switches it sits in the page and the
 * house that makes it sits in the layout.
 */

let on = false;
const heard = new Set<() => void>();

export const listening = {
  get: (): boolean => on,
  never: (): boolean => false,
  set(next: boolean): void {
    if (next === on) return;
    on = next;
    for (const f of heard) f();
  },
  subscribe(f: () => void): () => void {
    heard.add(f);
    return () => heard.delete(f);
  },
};

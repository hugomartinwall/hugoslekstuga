/** Send a robot out and write down what came back: the same game a visitor plays, stepped by hand. */
import type { Solid } from "../content/places";
import { TUNE } from "../content/tune";
import { createStore } from "../save";
import type { Sea } from "../sea/sea";
import { createGameState, type GameState } from "../sim/game-state";
import type { BreakId, RideEvent, RideResult } from "../types";
import { makeSight, type Bot } from "./see";

export type Outing = {
  /** From being put on the water to being on a wave, s; null when none took him. */
  wait: number | null;
  /** The first ride, or null when there was none worth a card. */
  ride: RideResult | null;
  events: RideEvent[];
  state: GameState;
};

/** One start at a break, until the first ride is over, or for so many seconds. */
export function sendOut(sea: Sea, solids: readonly Solid[], at: BreakId, time: number, bot: Bot, most = 110): Outing {
  const state = createGameState(sea, solids, createStore(null), { time, at });
  const sight = makeSight(state);
  const events: RideEvent[] = [];
  const h = 1 / TUNE.hz;
  let wait: number | null = null;
  let ride: RideResult | null = null;
  // Nobody waits for ever: without a wave in twenty seconds this start was a bad one.
  for (let i = 0; i < most * TUNE.hz && !ride && !(wait === null && i > 20 * TUNE.hz); i++) {
    state.step(bot.hands(sight.look()), h);
    for (const e of state.events) {
      events.push(e);
      if (e.k === "wave-on" && wait === null) wait = (i + 1) * h;
      if (e.k === "ride-over") ride = e.ride;
    }
    if (wait !== null && !ride && !state.scorer.riding) break;
  }
  return { wait, ride, events, state };
}

/** Somebody who stays out: everything that happens in so many seconds. Told the way back to the line-up, he takes it, a moment later. */
export function stayOut(sea: Sea, solids: readonly Solid[], at: BreakId, time: number, bot: Bot, seconds: number): { rides: RideResult[]; events: RideEvent[]; state: GameState } {
  const state = createGameState(sea, solids, createStore(null), { time, at });
  const sight = makeSight(state);
  const events: RideEvent[] = [];
  const rides: RideResult[] = [];
  let told = 0;
  for (let i = 0; i < seconds * TUNE.hz; i++) {
    state.step(bot.hands(sight.look()), 1 / TUNE.hz);
    for (const e of state.events) {
      events.push(e);
      if (e.k === "ride-over") rides.push(e.ride);
    }
    told = !bot.roams && state.hud().hint === "back" ? told + 1 : 0;
    if (told === 1.5 * TUNE.hz) state.goTo(null);
  }
  return { rides, events, state };
}

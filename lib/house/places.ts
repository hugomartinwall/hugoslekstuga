/**
 * The house as the page knows it: what stands where, and how each part is
 * looked at. House coordinates, metres: x right, y up, z toward the viewer,
 * cut open at z = 2.2 (scripts/house/README.md has the whole contract).
 */

import type { Stop } from "./engine/camera";

export type StopName = "house" | "surf" | "workshop" | "cellar" | "attic" | "about" | "hall";

export const STOPS: Record<StopName, Stop> = {
  /** All of it: the garden, the house, and the cellar glowing in the ground. */
  house: {
    box: [-6.4, 7.6, -4.5, 11.7],
    z: 2.2,
    az: 0,
    el: 3.5,
    fov: 21,
    turn: 47,
    sharp: 4.5,
    soft: 0.045,
    tall: { box: [-4.3, 5.7, -4.4, 18.9], el: 2.5 },
  },
  surf: {
    box: [-3.1, 4.2, 2.72, 6.78],
    z: 1.2,
    az: 5,
    el: 1.5,
    fov: 24,
    turn: 40,
    sharp: 2.6,
    soft: 0.07,
    tall: { box: [-2.0, 4.0, 2.72, 6.78], az: 3 },
  },
  workshop: {
    box: [-2.75, 2.75, 0.18, 2.82],
    z: 0.9,
    az: -5,
    el: 4,
    fov: 24,
    turn: 40,
    sharp: 2.4,
    soft: 0.09,
    tall: { box: [-1.6, 2.6, 0.18, 2.82] },
  },
  cellar: {
    // (wider to the right than the room is: the keys of the lift are there)
    box: [-4.75, 5.3, -3.5, -0.4],
    z: 0.4,
    az: 0,
    el: 2,
    fov: 24,
    turn: 34,
    sharp: 2.8,
    soft: 0.07,
    tall: { box: [-0.9, 4.0, -3.5, -0.4] },
  },
  attic: {
    box: [-3.4, 6.8, 6.6, 11.2],
    z: 0.8,
    az: 12,
    el: 5,
    fov: 24,
    turn: 46,
    sharp: 3.2,
    soft: 0.06,
    tall: { box: [-2.2, 4.6, 6.6, 11.6], az: 9 },
  },
  /** The About page: close to the maker and the model on the bench. */
  about: {
    box: [-0.9, 2.5, 0.35, 2.7],
    z: -0.6,
    az: -9,
    el: 6,
    fov: 24,
    turn: 30,
    sharp: 1.5,
    soft: 0.13,
    tall: { box: [-0.5, 2.4, 0.4, 2.7] },
  },
  /** The memory hall page: inside, a little closer than from outside. */
  hall: {
    box: [-4.4, 4.4, -3.35, -0.55],
    z: -0.4,
    az: 0,
    el: 3,
    fov: 28,
    turn: 26,
    sharp: 2.6,
    soft: 0.08,
    tall: { box: [-1.2, 1.6, -3.3, -0.8] },
  },
};

export type RoomName = "surf" | "workshop" | "attic" | "cellar";

/** The openings, as rectangles in the cut: what the pointer is over. */
export const OPENINGS: { room: RoomName; box: readonly [number, number, number, number] }[] = [
  { room: "surf", box: [-3.06, 4.16, 2.76, 6.66] },
  { room: "workshop", box: [-2.76, 2.76, 0.2, 2.76] },
  { room: "cellar", box: [-4.75, 4.75, -3.45, -0.45] },
  { room: "attic", box: [-3.2, 5.8, 6.7, 10.3] },
];

/** For the reflections: the inside of each room, and its middle. */
export const INSIDES: Record<RoomName, { min: [number, number, number]; max: [number, number, number]; at: [number, number, number] }> = {
  surf: { min: [-2.9, 2.95, -2.2], max: [4.0, 6.65, 2.2], at: [0.55, 4.8, 0.2] },
  workshop: { min: [-2.6, 0.45, -2.2], max: [2.6, 2.75, 2.2], at: [0.2, 1.7, 0.7] },
  attic: { min: [-2.7, 6.85, -2.2], max: [2.7, 10.1, 2.2], at: [0, 8.1, 0.6] },
  cellar: { min: [-4.6, -3.3, -2.6], max: [4.6, -0.5, 2.2], at: [0, -1.9, 0.6] },
};

/** What stands behind a column in the cellar, or behind the guest book, is seen (and flown to) a little from the right. Degrees. */
export const ASIDE: Partial<Record<string, number>> = { focus: 7, lorem: 7, roll: 7, sudoku: 7, sjokort: 12 };

/** The hollow of the wave: where the camera flies through. */
export const TUBE = { x: 1.0, y: 4.32 } as const;

/** Where the lip lands, and where the water leaves the house. */
export const LANDING = { x: 2.12, y: 3.36 } as const;
export const SPOUT = { x: 4.4, y: 2.945, z0: 0.6, z1: 1.0 } as const;

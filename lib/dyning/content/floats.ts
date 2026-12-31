/**
 * The glass floats: 24 of them, green and heavy, off a net somebody lost.
 *
 * They are the reason to go and look behind things. Each has a place, and
 * the place has a reason: most are where a boat would have left one, one
 * hangs where only a jump reaches, and five lie in the line of a wave, so
 * the wave picks them up and you meet them on the face. A float that
 * belongs to a named place is measured from it (content/places.ts), so it
 * moves with the arch or the pier if they are moved.
 *
 * The order is the save's: found floats are kept by number. Add at the
 * end, never in the middle.
 */
import { PLACES } from "./places";

export type FloatSpot = {
  /** Where it rests, m. The swell carries it from there and back. */
  x: number;
  z: number;
  /** Tied to something that stands, this high over the still sea, m. Without it: afloat. */
  hang?: number;
  /** Where that is, for whoever moves things about. */
  where: string;
};

const from = (place: string, dx: number, dz: number, where: string, hang?: number): FloatSpot => {
  const p = PLACES.find((q) => q.id === place);
  if (!p) throw new Error(`dyning: no place called ${place}`);
  const spot: FloatSpot = { x: p.x + dx, z: p.z + dz, where };
  if (hang !== undefined) spot.hang = hang;
  return spot;
};

export const FLOATS: readonly FloatSpot[] = [
  // The beach side: to be stumbled on, slowly, in warm shallow water.
  from("bryggan", 0, 64, "off the end of the pier, past the bath house"),
  from("bryggan", -30, 34, "between the pier and the breakwater"),
  { x: 60, z: 168, where: "the middle of the lagoon" },
  from("byn", 26, 52, "off the village porches"),
  from("gungan", 10, -26, "behind the swing"),
  { x: 546, z: 152, where: "the channel between the two islets" },
  from("vraket", 2, -24, "in the lee of the wreck"),
  from("tre-palmer", -6, 66, "outside the three palms, over the drop"),

  // In the line of a wave: between two of them it is only a float; on one, it comes up the face at you.
  { x: 275, z: 122, where: "the bar at Plask" },
  { x: -740, z: -178, where: "the middle of Långdans" },
  { x: -651, z: -488, where: "far down Långdans, for those who last" },
  { x: -177, z: 450, where: "in the throat of Strupen" },
  { x: 800, z: 842, where: "on the face of Mormor" },

  // Out.
  { x: 640, z: 1222, where: "behind Mormor, where she is still only a hill" },
  { x: -292, z: 330, where: "the deep of the pass" },
  { x: -1150, z: 300, where: "the open sea to the west, and nothing else" },
  { x: 1180, z: 150, where: "the open sea to the east" },

  // The far side of the island.
  from("tummen", 7, -27, "behind the thumb"),
  from("valvet", 0, 0, "under the arch, on a line", 6),
  from("syskonen", 7, -6, "between the siblings"),
  { x: 60, z: -1180, where: "the still water to the north" },
  from("grytan", 0, 0, "the middle of the crater"),
  from("grytan", -4, -168, "in the crater's door"),
  { x: 781, z: -590, where: "between the two stacks in the east" },
];

import { WORKS } from "./rooms";

/** What the small tag says when the pointer rests on a room. */
export const ROOM_NAMES: Record<string, [string, string]> = {
  surf: [WORKS.find((w) => w.room === "surf")!.title, "The surfing room"],
  workshop: ["The workshop", "Where it all gets made"],
  attic: ["Next room", "The timber has arrived"],
  cellar: ["Memory hall", "Everything from before the house"],
};

/**
 * What lies in the ground under the house, for whoever goes looking
 * (scripts/house/modules/land.py, FINDS).
 */
export const FIND_NAMES: Record<string, [string, string]> = {
  sandal: ["One sandal", "The other one got home"],
  marble: ["A marble", "It rolled away"],
  car: ["A toy car", "Parked"],
  key: ["A key", "Nobody knows to what"],
  horse: ["A wooden horse", "Somebody's first"],
  bottle: ["A bottle", "There is a letter in it"],
  pipe: ["A clay pipe", "He gave it up"],
  comb: ["A comb", "Its owner was particular"],
  geode: ["An ordinary stone", "Until it was cut in half"],
  mascot: ["Homo pixelensis", "Late internet age"],
  swimmer: ["A swimmer", "There was a warm sea here once"],
  ammonite: ["An ammonite", "It also kept adding rooms"],
};

/** The wooden peg who surfs the sitting room, all evening, for nobody. */

import * as THREE from "three";
import type { LoadedModel } from "./assets";
import { clamp, drift, mix, smooth, Spring } from "./motion";
import { ROOM, waterAt } from "./wave-shape";

export function createRider(model: LoadedModel) {
  const body = model.parts.get("rider");
  const head = model.parts.get("rider_head");
  const arms = [model.parts.get("rider_arm_l"), model.parts.get("rider_arm_r")];
  if (!body) return null;
  // the head and the arms belong to the body, so that they lean with it
  for (const p of [head, ...arms]) if (p) body.add(p);
  const lookY = new Spring(0, 0.9, 0.7);
  const lookX = new Spring(0, 0.9, 0.7);
  const line = new Spring(0.79, 0.35, 0.8);
  const lean = new Spring(0, 1.1, 0.5);
  const out = new Spring(0, 0.8, 1);
  let wobble = 0;

  return {
    group: body,
    /** `going`: somebody is flying into the wave: he goes in ahead of them. */
    step(t: number, dt: number, awake: number, pointer: THREE.Vector3 | null, going: boolean): void {
      body.visible = awake > 0.35;
      if (!body.visible) return;
      // up and down the face, forward out of the tube and back into its shade
      line.target = 0.782 + 0.016 * drift(t * 0.9, 0.31);
      out.target = going ? -2.4 : 0;
      const u = line.step(dt);
      const z = Math.max(ROOM.back + 0.45, 0.55 + 0.75 * drift(t * 0.45, 0.62) + out.step(dt));
      const v = clamp((ROOM.front - z) / (ROOM.front - ROOM.back), 0.02, 1);
      const w = waterAt(u, v, t, awake);
      const y = mix(ROOM.floor + 0.4, w.y, smooth(0.35, 0.9, awake));
      body.position.set(w.x, y + 0.02, z);
      lean.target = w.slope * 0.62;
      const roll = lean.step(dt);
      wobble = 0.05 * Math.sin(t * 2.7) + 0.03 * Math.sin(t * 4.3 + 1);
      body.rotation.set(0.05 * Math.sin(t * 1.9) - 0.04, 0.10 * Math.sin(t * 0.8) - 0.12, roll + wobble);
      const fall = Math.abs(lean.v) * 0.25 + 0.12 * Math.abs(Math.sin(t * 2.7));
      arms[0]?.rotation.set(0, 0.25 * Math.sin(t * 1.3), -(0.10 + 0.32 * Math.sin(t * 2.7 + 0.6) * (0.4 + fall)) - roll * 0.7);
      arms[1]?.rotation.set(0, 0.25 * Math.sin(t * 1.1 + 2), 0.10 + 0.32 * Math.sin(t * 2.7) * (0.4 + fall) - roll * 0.7);
      if (head) {
        lookY.target = pointer ? clamp((pointer.x - w.x) * 0.35, -0.8, 0.8) : 0.35 * drift(t * 0.5, 0.8);
        lookX.target = pointer ? clamp(-(pointer.y - y - 0.8) * 0.25, -0.4, 0.4) : 0;
        head.rotation.set(lookX.step(dt), lookY.step(dt), -roll * 0.55 - wobble);
      }
    },
  };
}

/** Written by scripts/house/index.mjs. Do not edit by hand. */

import type { ModelInfo } from "../engine/assets";
import letters from "./letters.json";
import rider from "./rider.json";
import surf from "./surf.json";

export const MODELS = { letters, rider, surf } as unknown as Record<string, ModelInfo>;

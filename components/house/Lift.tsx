"use client";

import { useEffect, useState } from "react";
import { ROOM_NAMES } from "@/lib/house/names";

/** A small drawing of the house at the edge of the window: press a storey. */
const FLOORS = [
  { stop: "attic", says: ROOM_NAMES.attic[0], w: "24px", cut: "polygon(50% 0, 100% 100%, 0 100%)" },
  { stop: "surf", says: ROOM_NAMES.surf[0], w: "28px", cut: "none" },
  { stop: "workshop", says: "For fun", w: "20px", cut: "none" },
  { stop: "cellar", says: ROOM_NAMES.cellar[0], w: "34px", cut: "none" },
] as const;

export default function Lift() {
  const [here, setHere] = useState("house");
  useEffect(() => {
    let id = 0;
    const read = () => {
      id = 0;
      const s = document.querySelector<HTMLElement>("[data-stop][data-here]");
      if (s?.dataset.stop) setHere(s.dataset.stop);
    };
    // the stage marks the sections on the same frame: read one later
    const on = () => {
      if (!id) id = requestAnimationFrame(() => (id = requestAnimationFrame(read)));
    };
    window.addEventListener("scroll", on, { passive: true });
    on();
    return () => {
      window.removeEventListener("scroll", on);
      cancelAnimationFrame(id);
    };
  }, []);
  return (
    <nav className="lift" aria-label="Rooms">
      {FLOORS.map((f) => (
        <a
          key={f.stop}
          href={`#${f.stop}`}
          data-wake={`room:${f.stop}`}
          data-go={f.stop}
          data-on={here === f.stop || undefined}
          aria-current={here === f.stop ? "location" : undefined}
          style={{ "--w": f.w, "--cut": f.cut } as React.CSSProperties}
        >
          <span>{f.says}</span>
        </a>
      ))}
    </nav>
  );
}

"use client";

import { usePathname, useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { pathFor } from "@/lib/clusters";
import type { HouseHandle, Thing } from "@/lib/house/engine/house";
import type { Sound } from "@/lib/house/engine/sound";
import type { Pads } from "@/lib/house/engine/camera";
import { listening } from "@/lib/house/listening";
import { FIND_NAMES, ROOM_NAMES } from "@/lib/house/names";
import type { StopName } from "@/lib/house/places";
import { findTool, tools } from "@/lib/tools";
import { isGameSlug } from "@/lib/clusters";

/**
 * The house behind the page.
 *
 * It lives in the layout, so going from the front page to About or down to
 * the memory hall is one camera move, not a page load. The pages know
 * nothing about it: they are plain HTML with a few attributes the stage
 * reads.
 *
 *   data-stop="surf"            a section, and where the camera looks there
 *   data-caption                the words in it: the picture keeps clear of them
 *   data-wake="room:surf"       pointing at this link wakes that room
 *   data-enter="room:surf"      following this link flies in through it
 *   data-go="surf"              this one only goes to that section
 *   data-follow                 a list that scrolls by itself (the memory hall
 *                               on a phone): the item being read leads the camera
 */

const START: Record<string, StopName> = { "/": "house", "/about": "about", "/memory-hall": "hall" };
/** Stops that have a still picture of their own. */
const POSTERS: Partial<Record<StopName, string>> = { house: "house", about: "about", hall: "hall", attic: "attic" };
const NONE: Pads = { l: 0, r: 0, t: 0, b: 0 };
const GAMES = tools.filter((t) => isGameSlug(t.slug)).map((t) => t.slug);

function parse(text: string | null | undefined): Thing | null {
  const [kind, name] = (text ?? "").split(":");
  if (kind === "room" || kind === "exhibit") return { kind, name } as Thing;
  return null;
}

/** Room for the words: which side of the window they cover, and how much. */
function padsOf(section: HTMLElement): Pads {
  const box = section.querySelector<HTMLElement>("[data-caption]");
  if (!box) return NONE;
  const w = window.innerWidth;
  const h = window.innerHeight;
  if (w / h < 1) return { ...NONE, b: Math.min(0.46, (box.offsetHeight + h * 0.05) / h) };
  const side = box.dataset.caption;
  const share = Math.min(0.42, (box.offsetWidth + w * 0.04) / w);
  if (side === "left") return { ...NONE, l: share };
  if (side === "right") return { ...NONE, r: share };
  if (side === "below") return { ...NONE, b: Math.min(0.3, (box.offsetHeight + h * 0.03) / h) };
  return { ...NONE, l: Number(box.dataset.room ?? 0) };
}

/** `lost`: this is the 404, whatever the address says; the attic is there. */
export default function Stage({ lost = false }: { lost?: boolean }) {
  const path = usePathname();
  const router = useRouter();
  const [cover, setCover] = useState<"" | "white" | "dark">("");
  const start = lost ? "attic" : START[path];

  // the light we flew into stays until the next page is there
  useEffect(() => {
    let b = 0;
    const a = requestAnimationFrame(() => {
      b = requestAnimationFrame(() => setCover(""));
    });
    return () => {
      cancelAnimationFrame(a);
      cancelAnimationFrame(b);
    };
  }, [path]);
  // the browser may have put this page away as it was left, dark: on Back it is shown again
  useEffect(() => {
    const show = (e: PageTransitionEvent) => {
      if (e.persisted) setCover("");
    };
    window.addEventListener("pageshow", show);
    return () => window.removeEventListener("pageshow", show);
  }, []);

  return (
    <>
      {start ? (
        <House
          start={start}
          leave={(thing, href) => {
            setCover(thing.kind === "room" ? "white" : "dark");
            router.push(href);
          }}
        />
      ) : null}
      <div className="cover" data-on={cover || undefined} aria-hidden="true" />
    </>
  );
}

function House({ start, leave }: { start: StopName; leave: (thing: Thing, href: string) => void }) {
  const canvas = useRef<HTMLCanvasElement>(null);
  const tag = useRef<HTMLDivElement>(null);
  const handle = useRef<HouseHandle | null>(null);
  const [phase, setPhase] = useState<"loading" | "here" | "still">("loading");
  const [done, setDone] = useState(0);
  const go = useRef(leave);
  const at = useRef(start);
  const stay = useRef<(() => void) | null>(null);
  useEffect(() => {
    go.current = leave;
    at.current = start;
  });

  // ---------------------------------------------------------- the house itself
  useEffect(() => {
    let gone = false;
    let house: HouseHandle | null = null;
    const reduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    const light = window.matchMedia("(pointer: coarse)").matches || window.innerWidth < 900 || ((navigator as { deviceMemory?: number }).deviceMemory ?? 8) < 4;
    const mouse = { x: 0, y: 0, tx: 0, ty: 0 };

    // the sound is fetched and made the first time somebody asks for it
    let sound: Sound | null = null;
    let asked = false;
    let ear = 0;
    const listen = async () => {
      const on = listening.get();
      if (!on) return sound?.set(false);
      if (sound) return sound.set(true);
      if (asked) return;
      asked = true;
      const { createSound } = await import("@/lib/house/engine/sound");
      if (gone) return;
      sound = createSound();
      sound.set(listening.get());
    };
    const deaf = listening.subscribe(() => {
      house?.radio(listening.get());
      void listen();
    });
    if (listening.get()) void listen();

    // On the way in somewhere. The last wish counts: whoever asks for another
    // room, or another page, while the camera is still flying does not end up
    // where it was going.
    let going = "";
    let late = 0;
    const enter = (thing: Thing, href: string) => {
      if (going === href) return;
      const flying = going !== "";
      window.clearTimeout(late);
      going = href;
      const out = () => {
        if (gone || going !== href) return;
        window.clearTimeout(late);
        going = "";
        go.current(thing, href);
      };
      if (!house || flying) return out();
      late = window.setTimeout(out, 4000);
      house.enter(thing, out);
    };
    stay.current = () => {
      if (!going) return;
      window.clearTimeout(late);
      going = "";
      house?.home();
    };

    const point = (thing: Thing | null) => {
      const el = tag.current;
      document.documentElement.toggleAttribute("data-over", !!thing);
      if (!el) return;
      const words = thing ? nameOf(thing) : null;
      el.toggleAttribute("data-on", !!words);
      if (words) {
        el.firstElementChild!.textContent = words[0];
        el.lastElementChild!.textContent = words[1];
      }
    };

    const pick = (thing: Thing) => {
      if (thing.kind === "exhibit") return enter(thing, pathFor(thing.name));
      if (thing.kind !== "room") return; // it has answered already
      const section = document.querySelector<HTMLElement>(`[data-stop="${thing.name}"]`);
      if (!section) {
        // on a page without that room: the room's own page
        if (thing.name === "cellar") document.querySelector<HTMLAnchorElement>('a[href="/memory-hall"]')?.click();
        return;
      }
      const near = Number(section.style.getPropertyValue("--near") || 0);
      const link = section.querySelector<HTMLAnchorElement>("a[data-enter], a[data-next]");
      if (near > 0.75 && link) link.click();
      else goTo(section);
    };
    const goTo = (section: HTMLElement) => section.scrollIntoView({ behavior: reduced ? "auto" : "smooth", block: "center" });

    (async () => {
      const [{ createHouse }, { MODELS, STAMPS }] = await Promise.all([import("@/lib/house/engine/house"), import("@/lib/house/models")]);
      if (gone || !canvas.current) return;
      try {
        house = createHouse(canvas.current, {
          base: "/house/",
          models: MODELS,
          stamps: STAMPS,
          light,
          reduced,
          start: at.current,
          games: GAMES,
          onProgress: (d) => setDone((was) => Math.max(was, d)),
          onReady: () => setPhase("here"),
          onLost: () => setPhase("still"),
          onPoint: point,
          onPick: pick,
          onFrame: () => {
            mouse.x += (mouse.tx - mouse.x) * 0.22;
            mouse.y += (mouse.ty - mouse.y) * 0.22;
            if (tag.current) tag.current.style.transform = `translate(${mouse.x.toFixed(1)}px, ${mouse.y.toFixed(1)}px)`;
            if (sound && house && ++ear % 6 === 0) sound.hear(house.ears());
          },
          onKnock: (what, pitch, force, side) => sound?.knock(what, pitch, force, side),
          onRadio: () => listening.set(!listening.get()),
        });
      } catch {
        setPhase("still"); // no WebGL here: the picture stays
        return;
      }
      handle.current = house;
      house.radio(listening.get());
      sync(house, true);
      if (process.env.NODE_ENV !== "production") (window as unknown as { __house: unknown }).__house = house;
    })();

    // ------------------------------------------------ what the page says
    let queued = 0;
    const onScroll = () => {
      if (queued) return;
      queued = requestAnimationFrame(() => {
        queued = 0;
        sync(house, false);
        const list = document.querySelector<HTMLElement>("[data-follow]");
        if (list && list.scrollHeight > list.clientHeight + 8) house?.wake(reading(list));
      });
    };
    const onMove = (e: PointerEvent) => {
      mouse.tx = e.clientX;
      mouse.ty = e.clientY;
    };
    const target = (e: Event, what: string) => (e.target as Element | null)?.closest?.<HTMLElement>(`[${what}]`) ?? null;
    const onOver = (e: Event) => {
      const el = target(e, "data-wake");
      if (el) house?.wake(parse(el.dataset.wake));
    };
    const onOut = (e: Event) => {
      if (target(e, "data-wake")) house?.wake(null);
    };
    // walking the page with the keyboard: go where the focus went
    const onFocus = (e: Event) => {
      onOver(e);
      const section = target(e, "data-stop");
      if (section && !section.hasAttribute("data-here")) goTo(section);
    };
    const onClick = (e: MouseEvent) => {
      if (e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey || e.defaultPrevented) return;
      const section = document.getElementById(target(e, "data-go")?.dataset.go ?? "");
      if (section) {
        e.preventDefault();
        return goTo(section);
      }
      const a = target(e, "data-enter") as HTMLAnchorElement | null;
      if (!a) return;
      const thing = parse(a.dataset.enter);
      if (!thing) return;
      e.preventDefault();
      enter(thing, a.getAttribute("href") ?? "/");
    };
    // the browser may keep this page and show it again on Back: come out
    const onShow = (e: PageTransitionEvent) => {
      if (!e.persisted) return;
      going = "";
      house?.home();
    };
    window.addEventListener("scroll", onScroll, { passive: true, capture: true });
    window.addEventListener("resize", onScroll);
    window.addEventListener("pointermove", onMove, { passive: true });
    window.addEventListener("click", onClick, true);
    window.addEventListener("pageshow", onShow);
    document.addEventListener("pointerover", onOver);
    document.addEventListener("pointerout", onOut);
    document.addEventListener("focusin", onFocus);
    document.addEventListener("focusout", onOut);
    return () => {
      gone = true;
      stay.current = null;
      window.clearTimeout(late);
      cancelAnimationFrame(queued);
      window.removeEventListener("scroll", onScroll, { capture: true });
      window.removeEventListener("resize", onScroll);
      window.removeEventListener("pointermove", onMove);
      window.removeEventListener("click", onClick, true);
      window.removeEventListener("pageshow", onShow);
      document.removeEventListener("pointerover", onOver);
      document.removeEventListener("pointerout", onOut);
      document.removeEventListener("focusin", onFocus);
      document.removeEventListener("focusout", onOut);
      document.documentElement.removeAttribute("data-over");
      document.documentElement.removeAttribute("data-live");
      deaf();
      sound?.destroy();
      house?.destroy();
      handle.current = null;
    };
  }, []);

  // another page, same house: fly there
  useEffect(() => {
    stay.current?.();
    const id = requestAnimationFrame(() => sync(handle.current, true));
    return () => cancelAnimationFrame(id);
  }, [start]);

  // asleep while it loads; if it cannot be drawn at all, the picture has the lights on
  const poster = `/house/poster/${phase === "still" && start === "house" ? "open" : POSTERS[start] ?? "open"}`;

  return (
    <div className="stage" data-phase={phase} aria-hidden="true">
      <picture>
        <source media="(max-aspect-ratio: 1/1)" srcSet={`${poster}-tall.webp`} />
        <img className="poster" src={`${poster}-wide.webp`} alt="" fetchPriority="high" />
      </picture>
      <canvas ref={canvas} />
      <div className="lighting" style={{ "--done": done } as React.CSSProperties}>
        <span />
      </div>
      <div className="tag" ref={tag}>
        <b />
        <i />
      </div>
    </div>
  );
}

function nameOf(thing: Thing): [string, string] | null {
  if (thing.kind === "exhibit") {
    const t = findTool(thing.name);
    return t ? [t.title, t.tagline] : null;
  }
  if (thing.kind === "toy") return null; // it says so itself
  return (thing.kind === "find" ? FIND_NAMES : ROOM_NAMES)[thing.name] ?? null;
}

/** The item of a list that is being read: a third of the way down. */
function reading(list: HTMLElement): Thing | null {
  const box = list.getBoundingClientRect();
  const line = box.top + box.height * 0.34;
  let best: HTMLElement | null = null;
  let bestD = Infinity;
  for (const a of list.querySelectorAll<HTMLElement>("[data-wake]")) {
    const r = a.getBoundingClientRect();
    const d = Math.abs(r.top + r.height / 2 - line);
    if (d < bestD) {
      bestD = d;
      best = a;
    }
  }
  return parse(best?.dataset.wake);
}

/** Read the page: which sections are in view, and how far between them. */
function sync(house: HouseHandle | null, flying: boolean): void {
  const sections = [...document.querySelectorAll<HTMLElement>("[data-stop]")];
  if (!sections.length) return;
  document.documentElement.toggleAttribute("data-live", true);
  const h = window.innerHeight;
  const line = window.scrollY + h / 2;
  const mids = sections.map((s) => {
    const r = s.getBoundingClientRect();
    return r.top + window.scrollY + r.height / 2;
  });
  let i = 0;
  while (i < mids.length - 2 && line > mids[i + 1]) i++;
  const j = Math.min(i + 1, mids.length - 1);
  const t = i === j ? 0 : Math.min(1, Math.max(0, (line - mids[i]) / (mids[j] - mids[i])));
  sections.forEach((s, n) => {
    const near = Math.max(0, 1 - Math.abs(line - mids[n]) / (h * 0.7));
    s.style.setProperty("--near", near.toFixed(3));
    s.toggleAttribute("data-here", near > 0.45);
  });
  house?.view(sections[i].dataset.stop as StopName, sections[j].dataset.stop as StopName, t, padsOf(sections[i]), padsOf(sections[j]), flying);
}

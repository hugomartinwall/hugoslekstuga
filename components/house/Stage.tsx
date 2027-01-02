"use client";

import { usePathname, useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { preload } from "react-dom";
import { pathFor } from "@/lib/clusters";
import type { HouseHandle, Thing } from "@/lib/house/engine/house";
import type { Ears, Sound } from "@/lib/house/engine/sound";
import type { Pads, Still } from "@/lib/house/engine/camera";
import { listening } from "@/lib/house/listening";
import { FIND_NAMES, ROOM_NAMES } from "@/lib/house/names";
import type { RoomName, StopName } from "@/lib/house/places";
import { TYPE } from "@/lib/house/type";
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
 *   data-through                an empty part of it, over the picture: a thumb
 *                               there scrolls the list, and presses go to the house
 *
 * What it says in return is on <html>, for the stylesheet: data-live (the page
 * is being read), data-over (there is something to press under the pointer),
 * data-going (the camera is on its way in, and the words step aside).
 */

const START: Record<string, StopName> = { "/": "house", "/about": "about", "/memory-hall": "hall" };
/** The room a page stands in: nobody has to be shown the way there. */
const HERE: Partial<Record<StopName, RoomName>> = { about: "workshop", hall: "cellar", attic: "attic" };
/** Stops that have a still picture of their own. */
const POSTERS: Partial<Record<StopName, string>> = { house: "house", about: "about", hall: "hall", attic: "attic" };
const NONE: Pads = { l: 0, r: 0, t: 0, b: 0 };
/** What there is to hear where no house is drawn: the evening, and the rooms through their walls. */
const OUTDOORS: Ears = { surf: 0.22, workshop: 0.22, attic: 0.22, cellar: 0.22, gust: 0, sea: 0, side: 0, into: 0, bee: 0, beeSide: 0 };
const GAMES = tools.filter((t) => isGameSlug(t.slug)).map((t) => t.slug);

function parse(text: string | null | undefined): Thing | null {
  const [kind, name] = (text ?? "").split(":");
  if (kind === "room" || kind === "exhibit") return { kind, name } as Thing;
  return null;
}

/**
 * How high the window is with a phone's browser bars in view, and how much of
 * the picture is behind them. The picture is always as high as the window is
 * without them (house.css), so that it stays as it is when they slide away.
 */
function heights(): { h: number; under: number } {
  const stage = document.querySelector<HTMLElement>(".stage");
  const h = stage?.querySelector<HTMLElement>(".low")?.offsetHeight || window.innerHeight;
  return { h, under: stage ? Math.max(0, 1 - h / stage.offsetHeight) : 0 };
}

/** The still picture that is shown, and which part of it (house.css) is in the window. */
function shown(stills: Record<string, Still>): (Still & { at: [number, number] }) | null {
  const img = document.querySelector<HTMLImageElement>(".stage .poster");
  const still = stills[img?.currentSrc.match(/([\w-]+)\.webp/)?.[1] ?? ""];
  if (!img || !still) return null;
  const [x, y] = getComputedStyle(img).objectPosition.split(" ").map((v) => parseFloat(v) / 100);
  return { ...still, at: [x, y] };
}

/** Room for the words: which side of the window they cover, and how much. */
function padsOf(section: HTMLElement): Pads {
  const box = section.querySelector<HTMLElement>("[data-caption]");
  const { h, under } = heights();
  /** So much of the window at the bottom, and what is behind the bars below it. */
  const below = (share: number): Pads => ({ ...NONE, b: under + (1 - under) * share });
  if (!box) return below(0);
  const w = window.innerWidth;
  if (w / h < 1) return below(Math.min(0.46, (box.offsetHeight + h * 0.05) / h));
  const side = box.dataset.caption;
  const share = Math.min(0.42, (box.offsetWidth + w * 0.04) / w);
  if (side === "left") return { ...below(0), l: share };
  if (side === "right") return { ...below(0), r: share };
  if (side === "below") return below(Math.min(0.3, (box.offsetHeight + h * 0.03) / h));
  return { ...below(0), l: Number(box.dataset.room ?? 0) };
}

/** `lost`: this is the 404, whatever the address says; the attic is there. */
export default function Stage({ lost = false }: { lost?: boolean }) {
  const path = usePathname();
  const router = useRouter();
  const [cover, setCover] = useState<"" | "white" | "dark">("");
  const [built, setBuilt] = useState(1); // so many times
  const start = lost ? "attic" : START[path];
  // the words are in the page's first picture (a game has letters of its own)
  if (start) for (const font of TYPE) preload(font, { as: "font", type: "font/woff2", crossOrigin: "anonymous" });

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

  return (
    <>
      {start ? (
        <House
          key={built}
          start={start}
          again={built > 1}
          rebuild={() => setBuilt((n) => n + 1)}
          leave={(thing, href) => {
            setCover(thing.kind === "room" ? "white" : "dark");
            // the old things are another site: the browser goes there itself (memory-hall/page.tsx says why)
            if (thing.kind === "exhibit") window.location.assign(href);
            else router.push(href);
          }}
          stayed={() => setCover("")}
          visit={(href) => router.push(href)}
        />
      ) : null}
      <div className="cover" data-on={cover || undefined} aria-hidden="true" />
    </>
  );
}

type HouseProps = { start: StopName; again: boolean; rebuild: () => void; leave: (thing: Thing, href: string) => void; stayed: () => void; visit: (href: string) => void };

/** How often the graphics card was taken away soon after it was given. */
let losses = 0;

function House({ start, again, rebuild, leave, stayed, visit }: HouseProps) {
  const canvas = useRef<HTMLCanvasElement>(null);
  const tag = useRef<HTMLDivElement>(null);
  const handle = useRef<HouseHandle | null>(null);
  const [phase, setPhase] = useState<"loading" | "here" | "still">("loading");
  const [done, setDone] = useState(0);
  const old = useRef(again);
  const anew = useRef(rebuild);
  const go = useRef(leave);
  const back = useRef(stayed);
  const walk = useRef(visit);
  const at = useRef(start);
  const stay = useRef<(() => void) | null>(null);
  useEffect(() => {
    anew.current = rebuild;
    go.current = leave;
    back.current = stayed;
    walk.current = visit;
    at.current = start;
  });

  // ---------------------------------------------------------- the house itself
  useEffect(() => {
    let gone = false;
    let house: HouseHandle | null = null;
    const calm = window.matchMedia("(prefers-reduced-motion: reduce)");
    const reduced = calm.matches;
    // whoever asks for less motion, or for more, while the house is here gets a house like that
    const onCalm = () => anew.current();
    calm.addEventListener("change", onCalm);
    const light = window.matchMedia("(pointer: coarse)").matches || window.innerWidth < 900 || ((navigator as { deviceMemory?: number }).deviceMemory ?? 8) < 4;
    const mouse = { x: 0, y: 0, tx: 0, ty: 0 };
    let tagW = 0;
    let tagH = 0;

    // The sound is fetched and made the first time somebody asks for it. What
    // plays it is made at once: an iPhone lets it begin only inside the press,
    // and by the time the rest has arrived the press is over.
    let sound: Sound | null = null;
    let asked = false;
    let hears = 0;
    const listen = async () => {
      const on = listening.get();
      if (!on) return sound?.set(false);
      if (sound) return sound.set(true);
      if (asked) return;
      asked = true;
      let speaker: AudioContext | null = null;
      try {
        // (a script that was asked for in vain is not asked for again until the whole page is)
        if (navigator.onLine === false) throw new Error("no line");
        speaker = new AudioContext({ latencyHint: "interactive" });
        speaker.resume().catch(() => {});
        const made = await import("@/lib/house/engine/sound");
        if (gone) return void speaker.close();
        sound = made.createSound(speaker);
      } catch {
        // it did not come, or this browser makes no sound: then the key does not
        // go on saying that it is on
        asked = false;
        void speaker?.close();
        if (!gone) listening.set(false);
        return;
      }
      sound.set(listening.get());
      // by the clock, not by the picture: the evening is there to be heard before
      // the house is, and where there is only a photograph of it
      hears = window.setInterval(() => {
        const room = HERE[at.current];
        sound?.hear(house?.ears() ?? (room ? { ...OUTDOORS, [room]: 1 } : OUTDOORS));
      }, 100);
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
    let arrive: (() => void) | null = null;
    let late = 0;
    let halted = false;
    /** The words step aside for as long as the camera is on its way in (house.css). */
    const aside = (on: boolean) => document.documentElement.toggleAttribute("data-going", on);
    const enter = (thing: Thing, href: string) => {
      if (going === href) return;
      const flying = going !== "";
      window.clearTimeout(late);
      going = href;
      const out = () => {
        if (gone || going !== href) return;
        window.clearTimeout(late);
        going = "";
        arrive = null;
        // a page without the house has files of its own to fetch, and has the line to itself
        if (!(href in START)) halted = !house || house.leave();
        go.current(thing, href);
        late = window.setTimeout(() => stay.current?.(), 12_000); // no line: nobody is left in the dark
      };
      arrive = out;
      if (!house || flying) return out();
      late = window.setTimeout(out, 4000);
      aside(true);
      house.enter(thing, out);
    };
    // Back out again, from wherever on the way we were.
    stay.current = () => {
      window.clearTimeout(late);
      going = "";
      arrive = null;
      aside(false);
      house?.home();
      back.current();
      if (halted) anew.current(); // half a house is no house
    };

    // A phone takes the graphics card from a page that is out of sight, and
    // does not give it back. When the page is looked at again the house is built
    // once more. But if it goes again at once, and again, it is too much for
    // this machine, and the still picture stays.
    const born = performance.now();
    let soon = 0;
    const mend = () => {
      window.clearTimeout(soon);
      if (!document.hidden) soon = window.setTimeout(() => anew.current(), 900);
    };
    const onTaken = () => {
      losses = performance.now() - born > 20_000 ? 1 : losses + 1;
      if (losses > 2) return;
      document.addEventListener("visibilitychange", mend);
      mend();
    };

    const point = (what: Thing | null) => {
      const el = tag.current;
      const thing = what?.kind === "room" && what.name === HERE[at.current] ? null : what;
      document.documentElement.toggleAttribute("data-over", !!thing);
      if (!el) return;
      const words = thing ? nameOf(thing) : null;
      el.toggleAttribute("data-on", !!words);
      if (words) {
        el.firstElementChild!.textContent = words[0];
        el.lastElementChild!.textContent = words[1];
        tagW = el.offsetWidth;
        tagH = el.offsetHeight;
      }
    };

    const pick = (thing: Thing) => {
      if (thing.kind === "exhibit") return enter(thing, pathFor(thing.name));
      if (thing.kind !== "room") return; // it has answered already
      const section = document.querySelector<HTMLElement>(`[data-stop="${thing.name}"]`);
      if (!section) {
        // this page is about another room: go to the one that was pressed
        if (thing.name !== HERE[at.current]) walk.current(thing.name === "cellar" ? "/memory-hall" : `/#${thing.name}`);
        return;
      }
      const near = Number(section.style.getPropertyValue("--near") || 0);
      const link = section.querySelector<HTMLAnchorElement>("a[data-enter], a[data-next]");
      if (near > 0.75 && link) link.click();
      else goTo(section);
    };
    const goTo = (section: HTMLElement) => section.scrollIntoView({ behavior: reduced ? "auto" : "smooth", block: "center" });

    (async () => {
      try {
        const [{ createHouse }, { MODELS, STAMPS }, { default: stills }] = await Promise.all([
          import("@/lib/house/engine/house"),
          import("@/lib/house/models"),
          import("@/lib/house/stills.json"),
        ]);
        if (gone || halted || !canvas.current) return;
        house = createHouse(canvas.current, {
          base: "/house/",
          models: MODELS,
          stamps: STAMPS,
          light,
          reduced,
          strict: process.env.NODE_ENV === "production",
          start: at.current,
          again: old.current,
          games: GAMES,
          still: () => shown(stills),
          onProgress: (d) => setDone((was) => Math.max(was, d)),
          onReady: () => setPhase("here"),
          onWait: (coming) => (coming ? setPhase("loading") : anew.current()),
          onLost: (taken) => {
            arrive?.(); // whoever was on the way in goes in
            setPhase("still");
            if (taken) onTaken();
          },
          onPoint: point,
          onPick: pick,
          onFrame: () => {
            mouse.x += (mouse.tx - mouse.x) * 0.22;
            mouse.y += (mouse.ty - mouse.y) * 0.22;
            // below the pointer and to its right (house.css), and always whole
            const x = Math.min(mouse.x, window.innerWidth - tagW - 30);
            const y = mouse.y + tagH + 32 > window.innerHeight ? mouse.y - tagH - 36 : mouse.y;
            if (tag.current) tag.current.style.transform = `translate(${x.toFixed(1)}px, ${y.toFixed(1)}px)`;
          },
          onKnock: (what, pitch, force, side) => sound?.knock(what, pitch, force, side),
          onRadio: () => listening.set(!listening.get()),
        });
      } catch (e) {
        // no WebGL here, or the engine never came: the picture stays
        if (process.env.NODE_ENV !== "production") console.error(e);
        if (!gone) setPhase("still");
        return;
      }
      handle.current = house;
      house.radio(listening.get());
      sync(house, true);
      if (process.env.NODE_ENV !== "production") (window as unknown as { __house: unknown }).__house = house;
    })();

    // ------------------------------------------------ what the page says
    let queued = 0;
    let noted = 0;
    let led = false; // by the list
    // Where somebody is on the page, for when the window gets another height: in
    // windows from the top, and the item of the list that is being read.
    let tall = heights().h;
    let wide = window.innerWidth;
    let place = 0;
    let read: HTMLElement | null = null;
    let put = -1; // how far down it was put the last time, by `onResize` and not by a hand
    const far = (list: HTMLElement | null) => window.scrollY + (list?.scrollTop ?? 0);
    const note = (list: HTMLElement | null) => {
      if (heights().h !== tall) return; // it has changed already: onResize wants to know how it was
      place = window.scrollY / tall;
      if (far(list) !== put) read = list && far(list) > 8 ? reading(list) : null;
    };
    note(document.querySelector<HTMLElement>("[data-follow]"));
    const onScroll = (e: Event) => {
      const own = e.target;
      if (own instanceof HTMLElement && own.matches("[data-follow]")) {
        // a list that scrolls by itself: the browser forgets where it was, so the page's place in the history keeps it
        window.clearTimeout(noted);
        noted = window.setTimeout(() => history.replaceState({ ...history.state, list: own.scrollTop }, ""), 150);
      } else if (own === document && document.querySelector(".scene")) {
        // where the page itself was it does know, but in pixels: how high the window
        // is says which room that is. (Not too often: Safari counts.)
        window.clearTimeout(noted);
        noted = window.setTimeout(() => history.replaceState({ ...history.state, seen: [window.scrollY, heights().h] }, ""), 350);
      }
      if (queued) return;
      queued = requestAnimationFrame(() => {
        queued = 0;
        sync(house, false);
        const list = document.querySelector<HTMLElement>("[data-follow]");
        const leads = !!list && list.scrollHeight > list.clientHeight + 8;
        if (leads) house?.wake(parse(reading(list)?.dataset.wake));
        else if (led) house?.wake(null);
        led = leads;
        note(list);
      });
    };
    // Every scene is as high as the window is. So in a window of another height (a
    // phone that is turned, a laptop that goes to full screen) the whole front page
    // has another length, and whoever was at a room would be at the next one. Under a
    // finger only a turned window counts. The bars of a phone's browser change nothing
    // here (`heights`), but there are apps that show a page in a window of their own,
    // and make that higher while one scrolls: then the page is not to move by itself.
    // (Much higher or lower is no bar. Then it shares the screen with another app.)
    const finger = window.matchMedia("(pointer: coarse)").matches;
    const onResize = (e: Event) => {
      const { h } = heights();
      const turned = window.innerWidth !== wide;
      wide = window.innerWidth;
      if (h && h !== tall) {
        const bars = Math.abs(h - tall) < tall * 0.25;
        tall = h;
        if (finger && !turned && bars) return onScroll(e);
        if (document.querySelector(".scene")) window.scrollTo({ top: place * h, behavior: "instant" });
        else if (read) {
          read.scrollIntoView({ block: finger ? "center" : "nearest", behavior: "instant" });
          put = far(read.closest<HTMLElement>("[data-follow]"));
        }
      }
      onScroll(e);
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
    // walking the front page with the keyboard: go where the focus went. (Not
    // after a press, which gives focus too: the page would move away under it.
    // And not when the whole window gets its focus back.)
    let left: Element | null = null;
    const onBlur = () => {
      left = document.activeElement;
    };
    const onFocus = (e: Event) => {
      onOver(e);
      const again = e.target === left;
      left = null;
      if (again) return;
      const section = target(e, "data-stop");
      if (section?.classList.contains("scene") && !section.hasAttribute("data-here") && (e.target as Element).matches(":focus-visible")) goTo(section);
    };
    const onClick = (e: MouseEvent) => {
      if (e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey || e.defaultPrevented) return;
      const a = target(e, "data-enter") as HTMLAnchorElement | null;
      if (going && !a && target(e, "href")) stay.current?.(); // somewhere else after all
      const section = document.getElementById(target(e, "data-go")?.dataset.go ?? "");
      if (section) {
        e.preventDefault();
        goTo(section);
        // whoever walks with the keyboard, or listens, comes along: the next step is into that room
        const name = section.querySelector<HTMLElement>("h1, h2");
        if (name) name.tabIndex = -1;
        return name?.focus({ preventScroll: true });
      }
      if (!a) return;
      const thing = parse(a.dataset.enter);
      if (!thing) return;
      e.preventDefault();
      enter(thing, a.getAttribute("href") ?? "/");
    };
    // Esc: the browser stops where it is, and we come out of the light
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") stay.current?.();
    };
    // the browser may keep this page and show it again on Back: come out
    const onShow = (e: PageTransitionEvent) => {
      if (e.persisted) stay.current?.();
    };
    window.addEventListener("scroll", onScroll, { passive: true, capture: true });
    window.addEventListener("resize", onResize);
    window.addEventListener("pointermove", onMove, { passive: true });
    window.addEventListener("click", onClick, true);
    window.addEventListener("keydown", onKey);
    window.addEventListener("pageshow", onShow);
    window.addEventListener("blur", onBlur);
    document.addEventListener("pointerover", onOver);
    document.addEventListener("pointerout", onOut);
    document.addEventListener("focusin", onFocus);
    document.addEventListener("focusout", onOut);
    return () => {
      gone = true;
      stay.current = null;
      window.clearTimeout(late);
      window.clearTimeout(soon);
      window.clearTimeout(noted);
      document.removeEventListener("visibilitychange", mend);
      cancelAnimationFrame(queued);
      window.removeEventListener("scroll", onScroll, { capture: true });
      window.removeEventListener("resize", onResize);
      window.removeEventListener("pointermove", onMove);
      window.removeEventListener("click", onClick, true);
      window.removeEventListener("keydown", onKey);
      window.removeEventListener("pageshow", onShow);
      window.removeEventListener("blur", onBlur);
      document.removeEventListener("pointerover", onOver);
      document.removeEventListener("pointerout", onOut);
      document.removeEventListener("focusin", onFocus);
      document.removeEventListener("focusout", onOut);
      document.documentElement.removeAttribute("data-over");
      document.documentElement.removeAttribute("data-live");
      aside(false);
      calm.removeEventListener("change", onCalm);
      deaf();
      window.clearInterval(hears);
      sound?.destroy();
      house?.destroy();
      handle.current = null;
    };
  }, []);

  // another page, same house: fly there
  useEffect(() => {
    stay.current?.();
    handle.current?.wake(null); // the link that was pointed at is gone
    const list = document.querySelector<HTMLElement>("[data-follow]");
    if (list && history.state?.list) list.scrollTop = history.state.list;
    const id = requestAnimationFrame(() => {
      // back in a window of another height: the same pixels are another room there
      const [y, was] = history.state?.seen ?? [];
      const { h } = heights();
      if (was && was !== h && document.querySelector(".scene")) window.scrollTo({ top: (y / was) * h, behavior: "instant" });
      sync(handle.current, true);
    });
    return () => cancelAnimationFrame(id);
  }, [start]);

  // asleep while it loads; if it cannot be drawn at all, or was here a moment ago, the picture has the lights on
  const poster = `/house/poster/${(again || phase === "still") && start === "house" ? "open" : POSTERS[start] ?? "open"}`;

  return (
    <div className="stage" data-phase={phase} aria-hidden="true">
      <picture>
        {/* a photograph for every common shape of window: the house takes over from it in the
            same place. On its side, a phone or a tablet has its own: its house is a lighter one */}
        <source media="(max-aspect-ratio: 1/1)" srcSet={`${poster}-tall.webp`} />
        <source media="(pointer: coarse) and (max-aspect-ratio: 17/10)" srcSet={`${poster}-wide-light.webp`} />
        <source media="(pointer: coarse)" srcSet={`${poster}-widest-light.webp`} />
        <source media="(max-aspect-ratio: 17/10)" srcSet={`${poster}-wide.webp`} />
        <source media="(max-aspect-ratio: 193/100)" srcSet={`${poster}-wider.webp`} />
        <img className="poster" src={`${poster}-widest.webp`} alt="" fetchPriority="high" />
      </picture>
      <canvas ref={canvas} />
      <div className="low" />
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

/** The item of a list that is being read: a third of the way down what one sees of it. */
function reading(list: HTMLElement): HTMLElement | null {
  const box = list.getBoundingClientRect();
  const over = list.querySelector<HTMLElement>("[data-through]")?.offsetHeight ?? 0;
  const top = Math.max(0, box.top + over);
  const line = top + (Math.min(window.innerHeight, box.bottom) - top) * 0.34;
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
  return best;
}

/** Read the page: which sections are in view, and how far between them. */
function sync(house: HouseHandle | null, flying: boolean): void {
  const sections = [...document.querySelectorAll<HTMLElement>("[data-stop]")];
  if (!sections.length) return;
  document.documentElement.toggleAttribute("data-live", true);
  const { h } = heights();
  if (!h || !window.innerWidth) return; // folded away: there is nothing to look at, and nothing to divide by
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

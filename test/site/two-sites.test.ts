import { existsSync, readFileSync, readdirSync, statSync } from "node:fs";
import { posix } from "node:path";
import ts from "typescript";
import { afterEach, describe, expect, it, vi } from "vitest";
import { OLD_ABOUT, OLD_HOME } from "../../lib/archive";
import { isGameSlug, pathFor } from "../../lib/clusters";
import { leaveGame } from "../../lib/leave-game";
import { findTool, tools } from "../../lib/tools";
import nextConfig from "../../next.config";

/**
 * Two sites in one (AGENTS.md has the rule). Everything built before the
 * site started over is an archive under app/(archive), kept as it was. The
 * new site is app/(house). Each has a root layout of its own.
 *
 * This suite holds the wall between them (the new site takes nothing from
 * the old look) and the doors: every old page is still there, the retired
 * toys' addresses still lead somewhere, and the way back from a toy is the
 * memory hall. What a visitor finally gets was checked by hand against the
 * built site when this was written.
 */

// Paths are written from the root of the repository, with "/".
const ROOT = posix.join(__dirname, "..", "..");
const isFile = (file: string) => {
  const path = posix.join(ROOT, file);
  return existsSync(path) && statSync(path).isFile();
};
const read = (file: string) => readFileSync(posix.join(ROOT, file), "utf8");

/** The code and stylesheets under these folders. One that is not there has none. */
function sources(...folders: string[]): string[] {
  return folders
    .filter((folder) => existsSync(posix.join(ROOT, folder)))
    .flatMap((folder) =>
      readdirSync(posix.join(ROOT, folder), { recursive: true, encoding: "utf8" }).map(
        (file) => posix.join(folder, file),
      ),
    )
    .filter((file) => /\.(tsx?|css)$/.test(file))
    .sort();
}

/** The files of this repository that a file imports, in any of the ways to say it. */
function imports(file: string): string[] {
  const named = file.endsWith(".css")
    ? [...read(file).matchAll(/@import\s+(?:url\()?["']([^"']+)["']/g)].map((m) => m[1])
    : ts.preProcessFile(read(file)).importedFiles.map((i) => i.fileName);
  return named.flatMap((name) => {
    if (!/^(@\/|\.\.?\/)/.test(name)) return []; // a package
    const path = name.startsWith("@/")
      ? name.slice(2)
      : posix.join(posix.dirname(file), name);
    const found = [path, `${path}.ts`, `${path}.tsx`, `${path}/index.ts`, `${path}/index.tsx`].find(isFile);
    if (!found) throw new Error(`${file} imports "${name}", and no such file was found`);
    return [found];
  });
}

/** These files, and everything they lead to. */
function reach(from: string[]): string[] {
  const seen = new Set(from);
  // A Set's walk also visits what is added on the way.
  for (const file of seen) {
    if (/\.(tsx?|css)$/.test(file)) imports(file).forEach((next) => seen.add(next));
  }
  return [...seen].sort();
}

const isNew = (file: string) => /^(app\/\(house\)|components\/house|lib\/house)\//.test(file);
const isOldLook = (file: string) => /^(app\/\(archive\)|components)\//.test(file) && !isNew(file);

describe("each page is in one of the two sites", () => {
  const pages = sources("app").filter((file) => /\/page\.tsx$/.test(file));

  it("every tool, every game and the two old pages are in the archive", () => {
    for (const path of [...tools.map((tool) => pathFor(tool.slug)), OLD_HOME, OLD_ABOUT]) {
      expect(pages).toContain(`app/(archive)${path}/page.tsx`);
    }
  });

  it("the new site has the addresses it begins with", () => {
    for (const path of ["", "/about", "/memory-hall"]) {
      expect(pages).toContain(`app/(house)${path}/page.tsx`);
    }
  });

  it("no page is outside both, and no layout is above both", () => {
    expect(pages.filter((page) => !/^app\/\((archive|house)\)\//.test(page))).toEqual([]);
    expect(isFile("app/layout.tsx")).toBe(false);
  });
});

describe("the wall between them", () => {
  it("the new site takes nothing from the old look", () => {
    const all = reach([...sources("app/(house)", "components/house", "lib/house"), "app/global-not-found.tsx"]);
    // The walk follows imports out of its own folder.
    expect(all).toContain("lib/site.ts");
    expect(all.filter(isOldLook)).toEqual([]);
  });

  it("the archive takes nothing from the new site", () => {
    const all = reach(sources("app/(archive)"));
    expect(all).toContain("components/ToolFrame.tsx");
    expect(all.filter(isNew)).toEqual([]);
  });

  it("the door from the new site to an old page is the browser's own", () => {
    // Next's link asks for such a page twice, and after a load that was called off not at all.
    const links = (file: string) => ts.preProcessFile(read(file)).importedFiles.some((i) => i.fileName === "next/link");
    expect(links("components/house/Bar.tsx")).toBe(true);
    expect(links("app/(house)/memory-hall/page.tsx")).toBe(false);
  });

  it("only the archive's layout imports the old stylesheet", () => {
    const code = sources("app", "components", "lib");
    expect(code.filter((file) => imports(file).includes("app/(archive)/globals.css"))).toEqual([
      "app/(archive)/layout.tsx",
    ]);
  });
});

describe("the old code knows that it moved", () => {
  const old = sources("app/(archive)", "components", "lib").filter((file) => !isNew(file));

  it('no link, no navigation and no question about the path still means "/" or "/about"', () => {
    const means =
      /(?:\bhref\s*[=:]\s*\{?|\b(?:push|replace|assign|prefetch)\(|\bpathname\s*[!=]==?)\s*["'`]\/(?:about)?["'`]/;
    // It knows what the old code used to say.
    for (const was of [
      '<Link href="/">',
      'href={"/about"}',
      'router.push("/")',
      'pathname === "/"',
      'window.location.pathname !== "/"',
      'location.href = "/"',
    ]) {
      expect(was).toMatch(means);
    }
    expect(old).toContain("components/HomeShell.tsx");
    expect(old.filter((file) => means.test(read(file)))).toEqual([]);
  });

  it("the way back from every tool and every game is the memory hall", () => {
    const goesThere = /(?:\bhref=\{|\bpush\()MEMORY_HALL\b/;
    expect(read("components/ToolFrame.tsx")).toMatch(goesThere);
    for (const { slug } of tools) {
      const page = `app/(archive)${pathFor(slug)}/Client.tsx`;
      const framed = imports(page).includes("components/ToolFrame.tsx");
      expect(framed || goesThere.test(read(page)), page).toBe(true);
      // A game is taken down on the way out (lib/leave-game.ts).
      if (isGameSlug(slug)) expect(read(page), page).toMatch(/\bleaveGame\(/);
    }
  });
});

describe("a retired toy's address", () => {
  // The two that people may still have: the toy's own, and the one it was
  // sent on to until the old homepage moved.
  const RETIRED = [
    ...["case", "cleantext", "convert", "diff", "pdf", "qr", "read", "typing", "stretch"].map(
      (slug) => ({ slug, was: `/tools/${slug}` }),
    ),
    ...["munch", "noodle"].map((slug) => ({ slug, was: `/games/${slug}` })),
  ];
  const redirects = async () => (await nextConfig.redirects?.()) ?? [];

  it("leads to the old homepage, which knows what the toy was", async () => {
    const names = read("components/HomeShell.tsx").match(
      /const RETIRED_NAMES: Record<string, string> = \{([^}]*)\};/,
    )?.[1];
    for (const { slug, was } of RETIRED) {
      expect(await redirects()).toContainEqual({
        source: was,
        destination: `/memory-hall/old-playhouse?retired=${slug}`,
        permanent: true,
      });
      expect(names, slug).toMatch(new RegExp(`\\n {2}${slug}: "`));
    }
  });

  it("so does /?retired=<slug>, which browsers remember, and no other query on /", async () => {
    const fromHome = (await redirects()).filter((r) => r.source === "/");
    expect(fromHome).toHaveLength(1);
    const [{ has, destination, permanent }] = fromHome;
    expect({ destination, permanent }).toEqual({
      destination: "/memory-hall/old-playhouse?retired=:slug",
      permanent: true,
    });
    expect(has).toEqual([{ type: "query", key: "retired", value: expect.any(String) }]);
    // Next matches the whole of the query's value.
    const value = new RegExp(`^${has?.[0].value}$`);
    for (const { slug } of RETIRED) expect(value.exec(slug)?.groups).toEqual({ slug });
    for (const other of ["", "roll", "qrs", "a-pdf", "picker"]) expect(other).not.toMatch(value);
  });

  it("is nobody else's now", () => {
    for (const { slug, was } of RETIRED) {
      expect(findTool(slug), slug).toBeUndefined();
      expect(sources(`app/(archive)${was}`, `app/(house)${was}`), was).toEqual([]);
    }
  });

  it("picker is not one of them: it became part of Roll", async () => {
    expect(await redirects()).toContainEqual({
      source: "/tools/picker",
      destination: "/tools/roll",
      permanent: true,
    });
  });
});

describe("leaving a game for the memory hall", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("takes the game down as the page goes, and starts it over if the page comes back", () => {
    const page = new EventTarget();
    const reload = vi.fn();
    vi.stubGlobal("window", Object.assign(page, { location: { reload } }));
    const shown = (persisted: boolean) =>
      page.dispatchEvent(Object.assign(new Event("pageshow"), { persisted }));

    const destroy = vi.fn();
    leaveGame(destroy);
    leaveGame(destroy); // the key pressed twice
    expect(destroy).not.toHaveBeenCalled();

    page.dispatchEvent(new Event("pagehide"));
    expect(destroy).toHaveBeenCalledTimes(1);

    shown(false);
    expect(reload).not.toHaveBeenCalled();
    shown(true); // the browser kept the page, with a game in it that is gone
    expect(reload).toHaveBeenCalledTimes(1);
  });
});

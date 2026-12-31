# Surferdude, the big wave one

`/games/surferdude`. Its first name was Dyning, Swedish for *swell*, and the
folders, the classes and the keys of the saved games keep that one: a saved
game must not get lost over a name. `/games/dyning` leads to the new address
for good. A surfing game that is a place
first: one tropical island, four waves, no levels and no goal. A swell
comes in from the south every 13 seconds, bends round the reefs, and
breaks where the bottom makes it. You stand on a board with a small
electric jet in its tail, so you can go anywhere and catch anything.
Plask is soft, Långdans is long, Strupen is hollow and Mormor is
thirteen metres high. Each ride is scored out of ten; 24 glass floats
are hidden about.

**Its place on the site.** The page is `app/(house)/games/surferdude/`, in the
house's half of the site, and it is not one of the old arcade games: no entry in `lib/tools.ts`, no icon, no cabinet, no drawn share
card. Its share picture is a frame of the game (`opengraph-image.jpg`
beside its page). The visitor comes in through the tube of the wave in the
house's sitting room, so the page begins white and the foam draws back
(`ui/wash.tsx`); every way out leads to `/#surf`, in front of that wave
again. `test/dyning/wiring.test.ts` holds its place, wherever it is.

**It has a look of its own**: everything is under `.dy` in the page's
`dyning.css`, every class begins with `dy-`, the letters are Familjen
Grotesk, and nothing is imported from `components/`. The words are all
in `lib/dyning/content/copy.ts`.

**The one idea: the wave is a sum, not a simulation.**
`scripts/dyning/terrain.py` shapes the island and the sea floor;
`swell.py` sends one swell over it and writes down, for every 3 m of
sea, when it arrives, how high it stands, which way it goes and how far
it has broken by then. That is `public/dyning/world.v1.bin`. At run time
the water at any place and moment is a pure function of those numbers
(`lib/dyning/sea/`): `profile.ts` is the shape of one wave, from a
swell to a lip that lands to white water.

- **It is written twice**, in `sea/sea.ts` for the board and in
  `sea/glsl.ts` for the graphics card. Change one, change the other.
  `test/dyning/parity.test.ts` runs the shader's small functions beside
  the TypeScript; `node scripts/dyning/parity.mjs` asks a real graphics
  context where it put each point (within 4 cm).
- **A point of water has two places**: where it rests (`a, b`) and where
  the wave has carried it (`x, y, z`). Under a lip there are three
  waters over one spot on the map, so everything that rides keeps its
  rest point and never looks up a height by `x, z`.
- **The board slides on that surface** under gravity
  (`sim/surface.ts`), with a rail that holds until it does not
  (`sim/rider.ts`). Every number that is a matter of taste is in
  `content/tune.ts`. Nothing pulls him along the wave: speed is height
  that has been spent.

| Where | What |
|---|---|
| `lib/dyning/sim/` | what is true: the rider, the rules, the score. A fixed step, no three, no DOM, no clock, no dice |
| `lib/dyning/bots/` | six pilots, from one who does nothing to one who hunts barrels |
| `lib/dyning/render/` | what is seen. `stage.ts` puts it together and knows nothing about playing, so the sea can be used without the game |
| `lib/dyning/audio/` | what is heard: recordings (below) and sound made on the spot, both driven by the wave beside him |
| `lib/dyning/ui/`, `input/` | the front door, the words on the water, the small map in the corner (`minimap.ts`), the chart with the settings beside it; keys, thumbs, a gamepad |
| `lib/dyning/game.ts` | the running game: `createDyning(root, canvas, opts)` gives a handle with `destroy()` |
| `lib/dyning/pace.ts` | fewer pixels, then a plainer sea, when a machine drags |

**There is a photographer in the channel** (`render/photo.ts`). Once a
frame it works out what the moment is worth; when it beats the best of
this ride so far, `game.ts` draws one extra frame from the water beside
him, copies it off the canvas and then draws the real one. The picture
of the best ride on each wave stays on the visitor's own device
(`dyning:photo:*`), and nowhere else.

**Its assets are files**, all same-origin under `public/dyning/`:
models from Blender (`scripts/dyning/blender/*.py`, Blender as a Python
module, no window), recordings polished with FFmpeg
(`scripts/dyning/sound.mjs`, which also writes
`lib/dyning/audio/recordings.ts`). They are built by hand, never in the
site's build. **The ocean recording is CC BY 4.0**: the credit in the
game and in `public/dyning/sound/credits.txt` has to stay.

**When you change how it rides**, run
`npx tsx scripts/dyning-balance.ts`: the pilots ride all four waves and
their table says who stays on, for how long, and for what score.

Keys: `hugoslekstuga:dyning:{save,muted,music,motion,quality}` and
`hugoslekstuga:dyning:photo:<wave>`, all through `lib/dyning/save.ts`. The
dev handle is `window.__dyning`, development only; its `run(hands, n)`
plays on without drawing, which is what a machine without a graphics card
needs.

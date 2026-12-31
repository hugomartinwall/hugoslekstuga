# The house that keeps growing

hugoslekstuga.com is one detailed miniature playhouse, cut open like a doll's
house. Every new thing Hugo makes gets a room, and the house grows. This folder
is the workshop where the rooms are built: Blender as a Python module, real
light baked with Cycles, exported for the browser. `kit.py` is the bench,
`modules/*.py` are the rooms, `textures.py` makes the surfaces from numbers.

    pip install bpy numpy pillow      # Blender 5.3 as a module, no display needed
    python scripts/house/textures.py
    python scripts/house/modules/<room>.py --preview /tmp/look.png --cam 0,2,9 --look 0,1.6,0 --fov 28
    python scripts/house/modules/<room>.py --draft    # quarter-cost bake
    python scripts/house/modules/<room>.py            # the real one
    node scripts/house/index.mjs                      # after every bake: tells the site
    node scripts/house/poster.mjs                     # the still pictures, last of all

## The picture

It is a winter evening in Sweden, the blue hour. Deep snow, black spruces, a
last warm band of light at the horizon. In the middle stands a tall, narrow,
slightly wrong little house, every storey added in another year and another
style. It is cut open toward us, and inside it is warm. On the middle floor a
real tropical wave barrels through a papered sitting room. Under the snow, in
the earth, a brick cellar glows with everything that was made before.

**The rule of the look: real materials, real light, toy inhabitants.** Wood is
wood, brick is brick, snow is snow, and the light is truly baked. But this is a
playhouse, so what lives here is made of painted, turned wood: peg people,
wooden animals, wooden tools. Nothing is low-poly on purpose, nothing is
cartoon-outlined, nothing is plastic. Think of a master model-maker's miniature
photographed with a long lens.

**What makes it impressive is density of believable detail**: a floor of
separate boards, a dented kettle, a drawer left open, a pencil that rolled
under the bench, nail heads, worn thresholds, books of different heights
leaning, a cable that sags. Every object should look as if someone put it there
for a reason, a little crooked. Tell small stories. Avoid symmetry, avoid empty
walls, avoid objects floating or clipping through each other.

**Colour.** Each storey owns its colours, so the rooms read apart from far away:

| Storey | Outside | Inside |
|---|---|---|
| attic, the next room | raw new pine, a blue tarpaulin | pale fresh timber, one harsh work lamp, blue night behind |
| the surfing room | ochre yellow boards, white trim | coral and deep green, brass, a warm sun of a lamp, turquoise water |
| the workshop | Falu red boards, white trim | honey pine, dusty green, warm lamplight, a fire |
| the cellar | granite, then earth | old brick and dark timber, near black, lit only by picture lamps and glowing pixels |
| the land | | snow in blue shade, warm light spilling on it from the openings |

## Coordinates (the contract, in metres)

x right, y up, z toward the viewer. The house is cut open at **z = 2.2**. Back
walls have their inner face at **z = -2.2** (the cellar: -2.6). Nothing of a
room may stick out past z = 2.2 toward the viewer, except by a finger's width.

| | floor (top) | ceiling (underside) | inner x | floor slab |
|---|---|---|---|---|
| cellar | -3.30 | -0.50 (vault may dip lower) | -4.6 .. 4.6 | -3.45 .. -3.30 |
| workshop | 0.45 | 2.75 | -2.6 .. 2.6 | 0.20 .. 0.45 |
| surf | 2.95 | 6.65 | -2.9 .. 4.0 | 2.75 .. 2.95 |
| attic | 6.85 | the roof | -2.7 .. 2.7 | 6.65 .. 6.85 |

* The snow lies at y = 0 near the house. The granite foundation shows from
  -0.50 to 0.20.
* Walls are 0.16 thick. **The room owns the inner 0.06** (its lining: boards,
  paper, plaster, from the inner face outward) and its own floor slab and
  ceiling lining. **The shell owns the outer 0.10** (structure and cladding).
* The surfing storey sticks out to the right of the others by about 1.4 m, on
  timber brackets. Its own small flat roof (x 2.9 .. 4.2, y 6.65 .. 6.95) is
  outside, under snow.
* The roof ridge runs front to back at x = 0, y = 10.15. The underside of the
  roof goes from there to the eaves at x = ±3.35, y = 7.15. The attic's knee
  walls stand at x = ±2.7 up to that slope. **The left slope is finished**
  (shell: tiles and snow, from the plane up; attic: rafters and boards below the
  plane). **The right slope is not**: attic owns everything there, open rafters,
  battens, a tarpaulin, sky showing through.
* A brick chimney breast runs through every storey against the back wall, x -1.9
  .. -1.1, z -2.2 .. -1.75. Each room builds its own piece of it. The shell
  takes it over above the roof (through the left slope, up to y = 10.9).
* The front leaves (module `leaves`) hinge at the outer edges, x = -2.76 and
  2.76 for the workshop, -3.06 and 4.16 for the surfing room, z = 2.3.

## How it is lit

The browser multiplies baked light maps with the surface colour. Four groups:
`lamp` (colour), `aux`, `sky`, `key` (grey). Sky and key come for free. A room
adds its own with `M.light("lamp" | "aux", ...)`. Good numbers: a room's main
lamp 120 to 220 W with radius 0.05 to 0.3, small ones 10 to 40 W. A lamp's
visible bulb or shade uses a material with `emit` (such as "bulb"); it gives no
light by itself, so always pair it with a light. Do not place a light inside a
closed solid.

A solid that is modelled inside out is black in the bake and invisible in the
browser, which draws only the front of a face. The kit looks for them
(`outward.py`) and turns them round; what it says on the way (`turned n pieces`)
is worth reading, because an open piece is yours to turn.

## What moves

Anything that should move in the browser goes in a `with M.part("name",
origin=pivot):` block. Everything else stays in the static part. `M.anchor()`
tells the browser where things are (steam, sparks, a screen, a pivot), and an
anchor with a part's own name says how that part moves (`axis`, `degrees`, a
`path` to follow).

A part is baked where it was made, and so is its shadow. That is right for a
lamp that sways and wrong for a porch that swings away with the wall: give such
a part `moves=True`, and what stays behind is lit as if it had never been there.

What a part does with itself, and what it does when it is pressed, is written in
`lib/house/engine/life.ts`, one function for each room: `r.give("cat", …)` gives
a part its ways if it was built, `r.toy(…)` makes it something a finger can
find, `r.shows` lists what the room shows by itself when somebody stands and
looks for a while. What only hangs is one line in `toys.ts`. Every sound is a
recipe in `sound.ts`. Two rules: under reduced motion a thing is still until it
is pressed, and whatever happens to it, it comes home again.
`test/house/life.test.ts` presses all of them for minutes and holds them to both.

## Budgets

Triangles: a room 60 to 140 thousand, the land 150, the shell 120, the leaves
40. Spend them where the eye goes. Hidden faces waste light-map space: use
`skip=`, and do not model what can never be seen. Materials: reuse the kit's;
tints are free (vertex colour), new materials cost a draw call. A picture
(poster, wallpaper, label) is a .webp in `public/house/tex/`, at most 1024 px,
drawn by you as SVG or HTML and rasterised with Playwright's Chromium, or made
with numpy. No downloads. No real brands, no real artworks.

## From here to the page

A bake leaves `public/house/<room>.glb`, its light maps `<room>_*.webp` (and
half-size `.s.webp` ones for phones) and `lib/house/models/<room>.json`, which
says what the room is made of, which parts move and where the anchors are.
`index.mjs` then packs the model (`.glb.gz`, unpacked in the browser), points
the materials at the surfaces in `public/house/tex/`, makes a phone's half-size
copy of the large ones and writes `lib/house/models/index.ts`. The site knows
only what that file lists, and asks for every file with the stamp it has there
(`?v=…`), so browsers can keep the files for good.

The engine is `lib/house/engine/`. It gives every material the baked light, the
sky, the visitor's small lamp and the reflections of its room; it hangs what
hangs, and it draws the wave, the snow, the smoke and the fire. A part or an
anchor it does not find is skipped, so a half-built house runs too.

The still pictures (`poster.mjs`) are photographs of the first moment on every
page: the house asleep on the front page, lit but with its other doors shut on
the pages further in. A visitor sees one while the rooms arrive. There is one
for each common shape of window (`SHAPES` there, `<picture>` in `Stage.tsx`), and
`lib/house/stills.json` says how each was taken: the real picture begins on
exactly the same spot, however the window has cut the still one, and the camera
goes to its own place from there (`greet` in the engine). Take them again when a
stop, a lamp or a room has changed.

## A new room, step by step

1. Decide where it goes. A big thing gets a room made for it, a small one can
   share: a shelf, a drawer, a corner of the attic. The attic is the next room,
   so when it is taken the roof goes up one storey (move the attic's and the
   roof's coordinates, add its storey to the table above).
2. Build `modules/<room>.py` on top of `kit.py`, look at it with `--preview`
   from the angles a visitor has, bake it, run `index.mjs`.
3. Tell the camera: a stop, an opening and an inside in `lib/house/places.ts`,
   and how its lamps rest and wake in `LAMPS` (`lib/house/engine/house.ts`).
4. Give it a name for the pointer in `lib/house/names.ts`, a storey in
   `components/house/Lift.tsx`, and an entry in `lib/house/rooms.ts`. The front
   page makes a scene of the entry by itself.
5. Put its page in `app/(house)/`. Leaving it leads back to `/`.
6. Give what moves in it a life (`lib/house/engine/life.ts`): what it does when
   nobody looks, and what it answers when it is pressed.
7. Take the pictures again (`poster.mjs`), run `npx vitest run test/house`.

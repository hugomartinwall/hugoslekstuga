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
    python scripts/house/modules/<room>.py --keep     # your latest, for the others to see
    python scripts/house/whole.py /tmp/look.png       # all of it, as the browser sees it
    python scripts/house/modules/<room>.py --with shell,leaves,land,yard,meadow    # the real one
    python scripts/house/modules/meadow.py            # after the others: who shades whom has changed
    node scripts/house/index.mjs                      # after every bake: tells the site
    node scripts/house/poster.mjs                     # the still pictures, last of all

What takes pictures, and what draws papers and signs, needs a browser that is not
one of the site's dependencies: `npm i --no-save playwright && npx playwright
install chromium`. The lettering is free fonts from the machine: Caladea, Liberation
Sans, Inter and Bitstream Charter (on Debian `fonts-crosextra-caladea
fonts-liberation fonts-inter xfonts-scalable`).

## The picture

It is a summer evening in a Swedish garden, about nine o'clock, and the sun is
still up: low, golden, behind the hedge. Somebody has carried a playhouse out
and put it down in the grass. It would fit under an arm. It is tall and narrow
and slightly wrong, every storey added in another year and another style, and
it is cut open toward us. Inside it is warm and somebody is home. On the middle
floor a real tropical wave barrels through a papered sitting room. Under the
lawn, in the earth, a brick cellar glows with everything that was made before.
Round all of it the real garden stands, blade by blade: a daisy looks in
through the sitting room's window, a bumblebee is as large as a dog.

**The first rule: nature is life size, what people made is toy size.** One
metre of the house is five and a half centimetres of the garden. So there are
no small trees, no small bushes and no small flowers anywhere outdoors: there
are blades of grass as high as a storey, real daisies, a real carrot in the
ground three metres long, a fallen apple somebody has leaned a ladder against.
And there are peg people, wooden animals, a tent made of a checked napkin and a
car made of a plank and four cotton reels, all to the scale of the house. That
is the whole joke and the whole beauty of it. `plants.py` has the list of sizes
and the plants. (Indoors a pot plant is a pot plant, and the trees outside a
painted window are painted.)

**The second rule: real materials, real light, toy inhabitants.** Wood is wood,
brick is brick, grass is grass, and the light is truly baked. But this is a
playhouse, so what lives here is made of painted, turned wood: peg people,
wooden animals, wooden tools, and now and then something a child has made of
what the garden had: a cow is a pine cone on four matches. Nothing is low-poly
on purpose, nothing is cartoon-outlined, nothing is plastic. Think of a master
model-maker's miniature, photographed in the grass with a long lens.

**What makes it impressive is density of believable detail**: a floor of
separate boards, a dented kettle, a drawer left open, a pencil that rolled
under the bench, nail heads, worn thresholds, books of different heights
leaning, a cable that sags. Every object should look as if someone put it there
for a reason, a little crooked. Tell small stories. Avoid symmetry, avoid empty
walls, avoid objects floating or clipping through each other.

**What is not here**: winter, and holidays. No snow, no ice, no frost, no
mittens, skis, skates or sledges, no stars or candle arches in the windows, no
wreaths, no Christmas lights, nobody in a red cap, no moose in red. No maypole
and no national flags either: it is an ordinary evening, the kind a summer is
made of. It should be just as true on any day somebody comes by.

**Colour.** Each storey owns its colours, so the rooms read apart from far away.
Red and white with a green plant beside it is Christmas again: next to the red
boards put yellow, sky blue, pink or cream, not white and green alone.

| Storey | Outside | Inside |
|---|---|---|
| attic, the next room | raw new pine, a blue tarpaulin | pale fresh timber, sun between the rafters |
| the surfing room | ochre yellow boards, white trim | coral wallpaper with a jungle on it, petrol and sea blue where something is painted, brass, a warm sun of a lamp, turquoise water |
| the workshop | Falu red boards, white trim | honey pine, dusty green, warm lamplight, sun on the rag rug |
| the cellar | granite, then earth | old brick and dark timber, near black, lit only by picture lamps and glowing pixels |
| the garden | | every green there is, gold where the sun gets through, cool and deep where it does not; flowers in small strong spots |
| the name | | painted toy letters, each its own colour, with sides of bare pine |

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

* The ground lies at y = 0 by the house; further out `garden.height(x, z)` says
  how high. The granite foundation shows from -0.50 to 0.20.
* Walls are 0.16 thick. **The room owns the inner 0.06** (its lining: boards,
  paper, plaster, from the inner face outward) and its own floor slab and
  ceiling lining. **The shell owns the outer 0.10** (structure and cladding).
* The surfing storey sticks out to the right of the others by about 1.4 m, on
  timber brackets. Its own small flat roof (x 2.9 .. 4.2, y 6.65 .. 6.95) is
  outside.
* The roof ridge runs front to back at x = 0, y = 10.15. The underside of the
  roof goes from there to the eaves at x = ±3.35, y = 7.15. The attic's knee
  walls stand at x = ±2.7 up to that slope. **The left slope is finished**
  (shell: tiles, from the plane up; attic: rafters and boards below the
  plane). **The right slope is not**: attic owns everything there, open rafters,
  battens, a tarpaulin, sky showing through.
* A brick chimney breast runs through every storey against the back wall, x -1.9
  .. -1.1, z -2.2 .. -1.75. Each room builds its own piece of it. The shell
  takes it over above the roof (through the left slope, up to y = 10.9).
* The front leaves (module `leaves`) hinge at the outer edges, x = -2.76 and
  2.76 for the workshop, -3.06 and 4.16 for the surfing room, z = 2.3.

## The garden

`garden.py` is the plan: how high the ground is, how wild, how trodden, and
which spots are taken (`PLOTS`, `ROOTS`). Whoever puts something outdoors asks it,
so that the land, the yard, the meadow and the browser agree. `plants.py` grows
things: put one into your own part with `M.grow(daisy(R, 9.0), at=…)`. A leaf or
a petal (materials `leaf` and `petal`) is not in the light map. At the end of a
bake the kit asks for every corner of it how much sky and how much sun gets
there, and the browser lights it, lets the sun through it and sways it.

`modules/meadow.py` is the grass and the flowers that stand everywhere. The
browser plants them, a few kinds many times over, so they cost almost nothing to
fetch; do not plant a lawn of your own. No flower grows in a plot, and grass only
where the plot's floor says `lawn` or `grazed`: ask for one, or move one, in
`garden.py`. And nothing grows through anything: every plant is held against the
walls and against what stands in the garden, turned until it has room, or left out.

It also leaves `meadow.bin.gz`: where every plant stands, and **the air**, a block
of small boxes round the whole house that says how much sun and how much sky there
is in each. Whatever has no light map of its own asks it: the grass, the soap
bubbles, the smoke, a butterfly, a part that was not baked. So it has to know what
throws a shadow: it reads what the others have left in `build/` (`HOUSE` and `YARD`
there), and is run after them.

`garden_view.py` is what stands behind all of it: the rest of the garden, a hedge,
birches, a red cottage and a table that is still laid, built in real metres,
photographed once all the way round and put out of focus the way a long lens does
it (`tex/garden.webp`, and `build/garden.exr` for `whole.py`). The browser shows it
wherever one sees past the grass, and things that shine mirror it. Take it again
only when the sun has moved, or what stands out there.

## How it is lit

The browser multiplies baked light maps with the surface colour. Four groups:
`lamp` (colour), `aux`, `sky`, `key` (grey). Sky and key come for free: the key is
the low sun, which stands **behind the garden and to the right** (`SUN` in the
kit), so the grass and everything thin is lit through and edged with gold, and
the side we look at lies in the soft light of the open sky in front of us
(`WINDOW`). The cut earth and the cellar get none of the sun, and stay dark and
snug. Through a back window the sun falls long over the floor, toward us.

A room adds its own with `M.light("lamp" | "aux", ...)`. Good numbers: a room's
main lamp 60 W where the evening does most of it (the workshop, the attic), up
to 190 W where the lamp does (the surfing room), with radius 0.05 to 0.3; small
ones 5 to 40 W. A lamp's visible bulb or shade uses a material with `emit` (such
as "bulb"); it gives no light by itself, so always pair it with a light. Do not
place a light inside a closed solid.

A room with a window can have more sun than the garden: an eye gets used to the
shade indoors, and then the sun on the floor is dazzling. That is a lamp in the
group `key`, a long way off and in line with the sun (the workshop has two).
What stands outdoors in its way, such as an open window, is named in its
`spares`, and gets the one sun there is. (Not in a room that is baked with
`better_light`, from `surf_light.py`: that does not know of `spares`.)
`whole.py` leaves such a sun out: look at it with `--preview`.

A solid that is modelled inside out is black in the bake and invisible in the
browser, which draws only the front of a face. The kit looks for them
(`outward.py`) and turns them round; what it says on the way (`turned n pieces`)
is worth reading, because an open piece is yours to turn.

What stands close to the house shades it. So keep your latest in `build/`
(`--keep`, ten seconds), look at all of it together (`whole.py`, from where the
browser's camera stands), and bake with the others round you
(`--with shell,leaves,land,yard,meadow`). `build/` is not in git: in a fresh
clone, `--keep` every module once before the first bake, the meadow after the
house and the yard. A bake stops when somebody it should stand beside is missing.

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
`lib/house/engine/life.ts` for the rooms and in `outside.ts` for the garden and
the outside of the house, one function for each module: `r.give("cat", …)` gives
a part its ways if it was built, `r.toy(…)` makes it something a finger can
find, `r.shows` lists what the room shows by itself when somebody stands and
looks for a while. What only hangs is one line in `toys.ts`. Every sound is a
recipe in `touches.ts`. Two rules: under reduced motion a thing is still until it
is pressed, and whatever happens to it, it comes home again.
`test/house/life.test.ts` presses all of them for minutes and holds them to both.

Who flies and crawls is modelled in `modules/critters.py`, at the origin, and goes
where it likes (`critters.ts`): to the flowers the meadow has marked (`perch:0` and
on), and to what is listed as `PERCHES` in that module, which are places on what
others have built. When a roof, a tent or a branch moves, those move with it: ask
`whole.py` for a picture, or send a ray down.

## Budgets

Triangles: a room 60 to 140 thousand, the land 110, the yard 130, the shell 120,
the leaves 40, the meadow 515 as planted (a phone plants 290). Spend them where
the eye goes. Hidden faces waste light-map space: use `skip=`, and do not model
what can never be seen. Materials: reuse the kit's; tints are free (vertex
colour), new materials cost a draw call. A picture (poster, wallpaper, label) is
a .webp in `public/house/tex/`, at most 1024 px, drawn by you as SVG or HTML and
rasterised with Playwright's Chromium, or made with numpy. No downloads. No real
brands, no real artworks.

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
hangs, and it draws the wave, the meadow, the bubbles, the smoke and the fire.
A part or an anchor it does not find is skipped, so a half-built house runs too.

The still pictures (`poster.mjs`) are photographs of the first moment on every
page: the house asleep on the front page, lit but with its other doors shut on
the pages further in. A visitor sees one while the rooms arrive. There is one
for each common shape of window (`SHAPES` there, `<picture>` in `Stage.tsx`), and
two more of the lighter house that a phone or a tablet on its side will draw.
`lib/house/stills.json` says how each was taken: the real picture begins on
exactly the same spot, however the window has cut the still one, and the camera
goes to its own place from there (`greet` in the engine). Take them again when a
stop, a lamp or a room has changed.

## A new room, step by step

1. Decide where it goes. A big thing gets a room made for it, a small one can
   share: a shelf, a drawer, a corner of the attic. The attic is the next room,
   so when it is taken the roof goes up one storey (move the attic's and the
   roof's coordinates, add its storey to the table above).
2. Build `modules/<room>.py` on top of `kit.py` and look at it with `--preview`
   from the angles a visitor has. Add its name to `HOUSE` in `modules/meadow.py`
   and to `ALL` in `whole.py`, `--keep` it, and look at all of it. Then bake it
   with the others round it, run `meadow.py` again, and `index.mjs` last.
3. Tell the camera: a stop, an opening and an inside in `lib/house/places.ts`,
   and how its lamps rest and wake in `LAMPS` (`lib/house/engine/house.ts`).
4. Give it a name for the pointer in `lib/house/names.ts`, a storey in
   `components/house/Lift.tsx`, and an entry in `lib/house/rooms.ts`. The front
   page makes a scene of the entry by itself.
5. Put its page in `app/(house)/`. Leaving it leads back to `/`.
6. Give what moves in it a life (`lib/house/engine/life.ts`): what it does when
   nobody looks, and what it answers when it is pressed.
7. Take the pictures again (`poster.mjs`), run `npx vitest run test/house`.

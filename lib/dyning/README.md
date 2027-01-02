# Surferdude, the big wave one

`/games/surferdude`. Its first name was Dyning, Swedish for *swell*, and the
folders, the classes and the keys of the saved games keep that one: a saved
game must not get lost over a name. `/games/dyning` leads to the new address
for good. A surfing game that is a place
first: one tropical island, four waves, a harbour town, no levels and no
goal. A swell comes in from the south every 13 seconds, bends round the
reefs, and breaks where the bottom makes it. You stand on a board with a
small electric jet in its tail, so you can go anywhere and catch anything.
Plask is soft, Långdans is long, Strupen is hollow and Mormor is
thirteen metres high. Each ride is scored out of ten and pays; 24 glass
floats are hidden about. And one steps off the board when one likes, and
walks (the second half of this guide, "On land").

**Two ways in.** The front door puts him on the water at Långdans in the
late afternoon, or in town in the morning, before his own shack
(`begin("home")` in `game.ts`). Until it has opened nothing happens: he is put there
behind it (`state.begin`) and takes no step, so nothing is booked, paid or told where
nobody sees it.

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
| `lib/dyning/bots/` | eight pilots, from one who does nothing to one who hunts barrels, and `runner.ts`, who runs the routes on land |
| `lib/dyning/render/` | what is seen. `stage.ts` puts it together and knows nothing about playing, so the sea can be used without the game |
| `lib/dyning/audio/` | what is heard: recordings (below) and sound made on the spot, both driven by the wave beside him |
| `lib/dyning/ui/`, `input/` | the front door, the words on the water, the small map in the corner (`minimap.ts`), the chart with the settings beside it; keys, thumbs, a gamepad |
| `lib/dyning/game.ts` | the running game: `createDyning(root, canvas, opts)` gives a handle with `destroy()` |
| `lib/dyning/load.ts` | what is fetched before one can play, and what comes after, the nearest first |
| `lib/dyning/inflate.ts` | unpacks it: the browser's own way, and where a browser has none, the unpacker that comes with three, fetched only then |
| `lib/dyning/pace.ts` | how many pictures a second and how many pixels are enough for anybody; fewer pixels, then a plainer sea, when a machine drags |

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
their table says who stays on, for how long, and for what score. `--open`
says which moments make a good first minute (`STATE.opening`). Whoever
has a wave coming up behind him waits for it by himself, however hard he
leans forward (`patience()` in `sim/world.ts`): most people miss their
first wave by running away from it.

**A board is a row of factors on `TUNE`** (`content/boards.ts`, `feel`),
all ones on Gamla, and a file of its own
(`public/dyning/board-ID.v1.glb`, painted by
`scripts/dyning/blender/boards.py`). To change how one rides, turn its row
and run `npx tsx scripts/dyning-balance.ts --boards` (table and drills) and
`test/dyning/boards.test.ts`: Gamla may not change by a bit, and each of
the others has to stay the best at something.

Keys: `hugoslekstuga:dyning:{save,life,errands,racks,muted,music,motion,quality,hands}`,
`hugoslekstuga:dyning:photo:<wave>` and `hugoslekstuga:dyning:ghost:<route>`,
all through `lib/dyning/save.ts`. `save` is the first version's record of
rides and has kept its shape; money, boards, clothes and routes are in
`life`, what people want from him in `errands`, and which of the boards
stands in which rack at home in `racks`. The dev handle is
`window.__dyning`, development only; its `run(hands, n, photos, feet)` plays
n sixtieths of a second without drawing (`photos`: with the photographer or
without), which is what a machine without a graphics card needs.

## On land

He steps off the board with it under his arm and the island goes on: a
town of five terraces, a pier, a village on stilts, tree houses, a road up
a mountain, a lighthouse. Thirteen routes run over it from a flag to a
bell, and a fourteenth down the mountain road for whoever has borrowed a
moped; money comes from riding, from routes, from what lies about and from
people who want something carried, and goes to nine boards and a wardrobe.
It is its own place: no name, face, sign or phrase in it is anybody
else's, and what people say is so (the rule at the head of
`content/feed.ts`).

**Measures.** Metres, seconds, radians; x east, y up, z south, the still sea
at 0. A yaw of 0 looks south and grows towards the east.
`content/legs.ts` is the law: how high he climbs, how far he jumps, what a
fall does. The island is built by it, so a change there is a change of
every route.

**How it is built.** The ground is `world.v1.bin` with the terraces and the
road of `content/grading.ts` cut into it; `land/survey.ts` gives one
`groundAt(x, z)` that is drawn and walked on. What stands on it are six
districts (`scripts/dyning/blender/{town_low,town_high,forest,coast,mountain,headland}.py`,
all made with `kit.py`, the loose things with `props.py`). Each script
writes a `.raw` (what it looks like) and a `.json` (what is said about it:
faces with a fabric, lines to hold, routes, spots, walks, lamps, names; see
`land/format.ts`). `npx tsx scripts/dyning/land-pack.ts BUILT` makes of
them:

| File in `public/dyning/` | What |
|---|---|
| `land.v1.bin` | what one stands on, holds, runs and reads: loaded at the door |
| `land-far.v1.bin` | the whole island as it looks from out there: loaded at the door |
| `land-<district>.v1.bin`, `props.v1.bin` | close up, in cells of 32 m, and the loose things: after play has begun, the nearest first |
| `cut-{1024,2048}.v1.avif` | the picture that signs, leaves and nets are cut out of: loaded at the door, for without it a palm is nothing at all. `cut-1024.v1.webp` is the same for a browser that cannot read AVIF, and only that one asks for it |
| `surfaces-{512,1024}.v3.bin` | the twenty-five surfaces: after the street he stands in. Until they are there a wall has its mean colour (`MEAN` in `render/surfaces.ts`) |
| `lamplight.v1.bin` | how the lamps light the sand and the turf, one number a metre, with the shadow of whatever stands before them: the first thing after play has begun |

After that `PILES=1 … coast.py` prints `content/piles.ts` (what stands in
the water, for the board to run into), and
`npx tsx scripts/dyning/pelle.ts` writes `content/pelle.ts`: Pelle, who races
him, runs the robot's own laps, and a lap that no longer begins at its flag
is left out by itself. And `npx tsx scripts/dyning/lamplight.ts` writes
`lamplight.v1.bin` out of the packed island.

`npx tsx scripts/dyning/run-routes.ts` sends a robot over every route with
the same legs he has. **A route is done when the robot gets to the bell**;
run it after every change to a district, to `legs.ts` or to `sim/walk/`, and
put its times into `content/routes.ts`: gold is 1.12 of the robot's, silver
1.45, bronze 2.2. What things pay and cost is all in `content/shop.ts`, and
`npx tsx scripts/dyning/economy.ts` sends robots out to earn a living by it.

| Where | What |
|---|---|
| `land/` | the format, the packed meshes, the ground, and `solid.ts`: what the ground and the walls answer when they are asked |
| `sim/walker.ts`, `sim/walk/` | his legs: one body, one move at a time, at 120 a second |
| `sim/roam.ts`, `sim/life/` | off the board and on to it; the shop, the coins, the routes, the bells, what people write |
| `sim/people/` | who is where at what hour: a sum of the place and the clock, nobody is stored |
| `sim/errands/`, `sim/moped/` | guests of the rules (`state.invite`): what people want carried, and eleven mopeds to borrow. All words are in `content/errands.ts` and `content/moped.ts` |
| `render/gait/`, `render/people/` | his body, and theirs: clips of real people laid over each other, feet nailed to the ground |
| `render/land.ts`, `surfaces.ts`, `shade.ts` | houses close up, across the square and from afar; the shadows |
| `render/follow.ts` | the camera on land |
| `render/{tokens,ghost,prints,errands,pelle,moped}.ts` | coins, his own best run in light, his photographs on the walls, what is carried, the boy who races him, what is driven |
| `render/pictures.ts` | the pictures of the models: unpacked when somebody wears or sees them, half as large on a phone |
| `render/{wares,hung}.ts` | what hangs in the board shop: the clothes of his own wardrobe, folded flat as they are when nobody is in them |
| `audio/{ashore,feet,places,people,radio,moped,errant}.ts` | what one hears there: `scripts/dyning/sound-land.py` makes the strips and `cuts.ts` together |

**After a journey the picture stays dark** until what stands there is laid
out (`stage.ready`), 2.5 seconds at the most. A phone fetches a district
only when he comes near it. Until then his feet do nothing, whatever is held
(`STANDS` in `game.ts`): a route's clock goes with his first step.

**Nobody gets stuck.** On an island with this many corners there is always one
he gets into and not out of again. `sim/walk/stuck.ts` watches for it: whoever
has pushed for five seconds (ten, if he has not jumped) and found every way
round shut is put back where he last stood well, in the dark that also follows a
fall, and the second time within half a minute on the beach. Whoever leans on a
wall, turns on the spot or plays with the stick is left alone. In the open, on
land or in the water, quick keys do not get him going either, so a way that he
pushes only for moments counts as shut only while something is at his sides
(`rubs` in `sim/walker.ts`). Whoever comes ashore begins anew (`forget`): where
he walked before he went to sea may be half a mile away. It is a net and no
more: a corner that somebody finds wants mending all the same. "Climb up" from
the board is therefore only offered where all of him has room, by the same test
the legs use (`fits` in `sim/walk/near.ts`), and not only the middle of him. And
what is offered holds: the page looks for it five times a second, and until he
presses the board has glided on or a wave has pushed it (`getOff` in
`sim/game-state.ts`).

**A board lies where he puts it** (`sim/life/setdown.ts`). He leans it on the
wall before him, stands it in the sand, or lays it down on its fins and its
belly over the two highest things under it: a kerb, a step, the keel of a boat.
Nothing comes up through it, none of its ends is in a wall or in the hill, it is
not laid down under water, nor in whoever he talks to if there is another place,
and where there is no room for it he keeps it. Whoever drops it, whistles for it
or comes home with it asks there. How it lies and how it leans is worked out from
the shape of each board (`size.lies` and `size.leans` in `content/boards.ts`).

**A ladder brings him to where it ends.** Whoever pushes on is brought up by
that alone: half way he gets off it only on to a floor that it stands close to,
never on to what it stands on or on to the top of a wall beside it, and with the
last rung in his hands or a roof over his head he takes whatever his hands can
reach (`climbStep` in `sim/walk/climb.ts`). Down it is the same: who pushes on at
its foot is off it, on to the ground a step further down or into the water, and
only where there is neither does he hold on. The picture comes round behind him on
the way, so the key that took him over the edge is read by the view it was pressed
in for as long as it is held, and at its foot, where the picture still looks at the
ladder, until it has come round and says the same (`readBy` in `sim/roam.ts`): or he
would go up it again. Whoever turns the picture himself down there goes where it
looks as soon as that is no longer the ladder. What a ladder asks of a district is room for him all the way
up, and a floor within his arm's length of its last rung.
`test/dyning/ladders.test.ts` climbs every one of them on the packed island: a
porch or a rail that is moved can shut one off, and it looks no different for that.

**His moves are recordings of people** (`public/dyning/moves.v1.bin`,
written by `scripts/dyning/moves.py`): the data used in this project was
obtained from mocap.cs.cmu.edu. The database was created with funding from
NSF EIA-0196217. **His body and the islanders'** are made in Blender from
MakeHuman's base mesh and its CC0 parts (`scripts/dyning/blender/man.py`,
`people.py`). Where every surface, sound and body comes from stands in
`public/dyning/credits.txt` and `public/dyning/sound/credits.txt`; what is
not free of all claims keeps its line there and in the game.

## What the next one has to know

**Things that are written in two places, and have to agree.**

- The wave: `sea/sea.ts` and `sea/glsl.ts` (above).
- What the ground is at a place, sand or turf or litter: the shader in
  `render/terrain.ts` (`FRAGMENT_BODY`) and `makeReader` in `render/near.ts`,
  by which shells and tufts are laid out.
- How dark wet sand is: `render/terrain.ts` (`wet`) and `render/seabed.ts`
  (`sand *=`, what one sees of the bottom through the water). They meet at the
  waterline, and there would be a seam.
- The warm light that the ground and the walls send back into the shade: `dyBack` in
  `render/land.ts`, `dyGround` in `render/skin.ts`, and `back` in `render/moped.ts` and
  `render/boards.ts`, with the same numbers. Where they part, whoever stands in a street
  is as blue as a ghost.
- How bright a lamp is: `lit` in `scripts/dyning/blender/kit.py` paints it into walls,
  floors and streets, and `LAW` in `render/lamps.ts` lights everything else by it, he
  and the sand first of all. How strong each lamp is (`power`) comes with the island.
  Where they part, he stands in a bright room as a shadow. Nobody's lamps belong in the
  scene's own light: that falls on the whole island, and by night it is the sky and
  nothing else. So a new thing that is not baked in Blender asks for the lamps itself
  (`underLamps` in `render/lamps.ts`), or it is black in a lit street. Those are the lamps
  nearest to him, and a dozen metres off they say nothing any more: what one sees while he
  is somewhere else asks for the lamps of its own place. What stays there has a set of its
  own (`lampSet`, `land.lampsNear`: the cat, the boards in the shop, his photographs, and
  his own board once he has left it somewhere), and what walks about has one answer for all
  of it (`land.lampAt`: people and what they hold, mopeds, coins). Walls stand before lamps in both
  halves too: for him a line is drawn to the nearest of them, for the ground it is worked
  out beforehand (`land/lamplight.ts`).
- How white water is lit: the shader in `render/water.ts`, and `sunAt`, `white` and
  `green` in `render/spray.ts`. Where they part, drops have another colour than the foam
  they leave.
- When his hand lets go of the board and takes it: the times of `put` and `pick`
  in `sim/roam.ts`, and the shares in `carry.update` (`render/gait/carry.ts`).
- The twenty-five surfaces and their order: `LAYERS` in
  `scripts/dyning/blender/kit.py`, `SURFACES` in `land/mesh.ts`, `MEAN` in
  `render/surfaces.ts`. A surface more is a new file name. What is lighter than its
  picture (dressed stone: the aqueduct, the temple, the steps in the forest) wears the
  same surface with 128 on top of its number: `LIGHTER` there, `DRESSED` in
  `land/mesh.ts`. A tint can only darken.
- `man.v1.glb`, `wear.v1.glb` and `render/skin.ts`: what lies under his
  clothes is marked in the body by `man.py` and cut away by the wardrobe. He
  is never without: trousers cannot be taken off (`needed` in
  `content/shop.ts`), and until anything else has come he has his first
  clothes on (`FIRST_LOOK` in `content/wardrobe.ts`).
- What people say and what is so: a number in a line of `content/errands.ts`
  is the number in the table beside it, and a test reads both. What is on a tag in
  Brädgården (`content/wardrobe.ts`) is read with the thing itself before him.
- The board shop's clothes. He tries on what he stands before and sees both, so what
  hangs there is the piece he gets, out of `wear.v1.glb`. `town_low.py` builds empty
  hangers, wooden heads and pegs (`hanger`, `head`, `nose`), and the light that is baked
  there knows of the clothes by boxes nobody sees (`stock`); `PLACES` in `render/wares.ts`
  hangs them there, and `HOW` says by which height in the file each is hung. He stops
  before the clothes at a wall nobody sees (`boathouse`, the `solid_faces` after the
  hangers): without it he stands in among them. Something more to buy needs a spot of
  the kind `wear` and a line in `HOW`.
- Seat, grips, pegs, rack and lamp of a moped: `MACHINE` in
  `content/moped.ts` and in `scripts/dyning/blender/moped.py`; the suite
  compares them through the file. His body on it is a clip, so a seat or a
  peg that moves by more than three centimetres means new moves (`moves.py`).
- The road down the mountain, Kulverten and Brädorna are functions of
  `mountain.py`, and `headland.py` builds them (`from mountain import *`): after a
  change there build both.

**Things that have to be done after others.** A district again: `land-pack.ts`,
`lamplight.ts` (or a lamp that has moved lights the sand where it used to hang),
`pelle.ts`, `run-routes.ts`, and the medals if a route has changed. The mountain
road (`ROAD` in `content/grading.ts`) or the race down it (`RACE` in
`content/moped.ts`): the same, for the packer puts the race into the island.
Where the mopeds stand is in `content/moped.ts` alone; a prop named `moped` in a
district is left out. His body or his tops again: `errands.py`, which lays the
straps of the bag on his clothes.
The tables `audio/recordings.ts` and `audio/cuts.ts` are written by
`sound.mjs` and `sound-land.py` along with the files: change the script, never
the table.

**Files that come late.** Everything after the first load may come first, last or
never, once more when the picture was lost, and also after the game has been
left (`loadRest`, `test/dyning/late.test.ts`). What had no line is asked for again every ten
seconds. So whatever needs two of them has to be content with either order:
Pelle is made of the islanders and comes with the errands (`meet` in
`render/errands.ts`). Mopeds and errands are not there before the island is
(`state.land`), so the stage asks for them each time and is not handed them
once. And in `game.ts` and `stage.ts` no function that lives on may name
`assets`: it would keep the whole first load, some sixty megabytes, for as long
as the game lasts. Take what is needed into a name of its own.

**A file packed in another way gets another name.** Browsers ask again for what
lies in `public/`, but a page from yesterday may still be open: `.v1.` becomes
`.v2.` in the script and in `load.ts` together.

**A copy of a model is not a copy of its shapes.** `clone()` gives him new bones
and the same body, and the wardrobe cuts in that body. Whoever wears something
else than he does needs shapes of his own (`render/ghost.ts`,
`test/dyning/ghost.test.ts`). For the same reason the shop is handed `wear.v1.glb`
before the wardrobe is (`rest.wear` in `stage.ts`).

**`state.events` are those of the last call of `state.step` only**, in which there
may be no tick of 1/120 s or twelve of them. Whoever calls it more than once
between two pictures listens after each (`happen` in `game.ts`). An event is
never the only place where something true is told: what comes too late to hear it
asks for what is so now (`state.mode`, `state.life`).

**A lost picture is made again.** A phone takes the graphics card away when it
likes. `mend` in `game.ts` then builds a whole new stage on a new canvas while
the rules stand still. So nothing that is true may live in `render/`, and
whatever makes a texture or a listener gives it back in `dispose`. Nothing of the
old stage can be used in the new one either: once a picture is on the card its
copy in JavaScript is let go (`handOver` in `render/pictures.ts`), and all of it
is made again out of the files.

**A new material is made before it is seen.** The card needs up to half a second
to make a program, so what comes in late goes through `rehearse` in `stage.ts`
first: it unpacks the pictures, hands them over one a frame and has the programs
made beside the game. What will need a stuff only later (the first glass, a
board) keeps one invisible mesh with it in its group from the start, or goes
through `attire`. A phone looks at sixteen pictures in one shader and the ground
uses all of them; it has room for 224 rows of uniforms.

**A good computer gets hot before it gets slow.** A machine that drags says so, and gets
fewer pixels. A good one gives what it is asked for until its fans run, and nothing in the
game can hear them. So some limits hold for everybody. No more than about sixty pictures a
second (`createBeat` in `pace.ts`, for the drawn sea behind the door as well): a MacBook's own
screen asks for a hundred and twenty. No more pixels than an eye can use (`MOST`), though an
ordinary screen gets every one of its dots. And nothing is painted only to be covered:
`render/order.ts` says who goes before whom. A new thing says nothing and is painted with the
houses; what is full of holes, like leaves, takes `TURN.plants`; what lies on the water goes
into `laid` in `render/creatures.ts`, or the sea is painted over it as soon as he goes ashore,
and wears `ON_WATER`, or it is painted on whoever sticks up out of the sea.
At sea nineteen twentieths of a picture are the pixel shader in `render/water.ts`, and every
line of it is paid for three million times. Slow noise is read there with `softly`, one look
instead of up to sixteen aslant, and what is seen only close by or only in a barrel stands
behind an `if`. What something costs can be measured without a graphics card: Chromium with
`--use-angle=swiftshader` paints in the processor. Put up one moment, draw it with
`draw(0)`, read one pixel back to wait for it, and compare with the same moment before the
change, in time and pixel by pixel. Only remember what kind of stick it is: one look at a
picture takes it as long as six hundred to two thousand sums, and a real card, which has
workers of its own for that, perhaps sixty. So it says which of two ways of looking is the
cheaper, and not whether a look is worth a sum.

**The camera at sea never loses him** (`createSeaRig` in `render/camera.ts`). It stands
on the wave with him, towards the beach, and lets go of a wave that has gone on without
him (`grip`). Then it follows the line from his chest to where it stands (`air`) and comes
nearer until no water lies on it; on open water, and only there, it may rise and look over
a ridge (`lookout`). It asks about the sheets of water over a spot (`sheetsAt`) and never
about "the height": under a lip there are three. Last of all it turns towards him, as
little as it takes to have him in the picture (`within`, `keep`), which on an upright
phone is often. Each of these has been a flicker on the way here, so whoever changes one
runs `test/dyning/camera.test.ts` (a thumb that knows nothing, on a wide page and a tall
one) and then looks at a ride under the lip.

**And it goes round him on the side of the beach.** When he turns, the short way is half
the time the one over the wave: a climb, a look down on his head, and a whirl. So with a
wave at his back (`rear`) it goes the other way, however far that is, no faster than
`ROUND_HIM` and not at once (`SET_OFF`). Before the wall it keeps its distance and looks at
him; where he goes over the crest it goes over with him, and so does the view (`gone`).
To which side he is going to ride is a guess until the wave has him, and another guess is
another walk round him: it stays with the first until his nose has said something else for
a while (`PATIENCE`). Nobody holds a thumb quite still, so a nose a little to the other side
of the way to the beach is no turn yet, on a wave either (`strays`): it has to stay there
twice as long. With calm motion it does not go down with him when he falls. It waits
on the water, the further off the higher the wave takes it (`afloat`), and where the way
up there is through water it is there at once. The same tests hold all this in numbers, on
a wide page and on three phones: how far down it looks, how steeply it stands over him, how
fast it turns, and how long half of him is cut off. Whoever moves a limit there looks at
the ride first, upright too.

**Spray is asked for by how big it is.** `burst(kind, pos, size, dir)` in
`render/spray.ts`: a `splash` is 0 to 1, with a velocity (under 0.3 it is a foot or a
hand), a `float` 0 to 1, and a `lip` or a `fall` as many metres as the wave is high. What
the waves throw by themselves nobody asks for. The big drops on the lens are
`render/post.ts`; `landing` keeps them off the place where he is, so whoever draws a
picture says where that is (`him`).

**What lies under no alpha may be gone.** Safari unpacks a picture onto a canvas, and
a canvas holds colours times their alpha: under little of it slopes are lost, and in the
holes between leaves and strands there is black, which bleeds into every edge and every
smaller copy. So the game asks the browser which kind it is (`probe` in
`render/pictures.ts`) and gives the holes the colour of what is nearest again
(`fillHoles`), and a picture that says something in all four channels keeps its alpha in
the upper half (`lifted` in `surfaces.py`, `RELIEF_GLSL` in `render/surfaces.ts`). This
was made against a page that unpacks its pictures that way, not against a real Safari.

**`low` is not the poor man's version, it is the iPhone.** Safari never says more
than four cores, so every iPhone has the lowest tier by itself, with the pictures
half as wide, the small surfaces, and a district only when he is within 240 m
of it. Whoever changes how something looks looks at it there too. What it
carried when this was written, all six districts walked through: 138 MB in
JavaScript, 313 MB on the card, 60 to 130 calls and 210 to 490 thousand triangles
a picture, no program made in the middle of play, 26 MB after `destroy()`. The
clothes in the board shop came after that: 13 calls and 41 thousand triangles more
while he is there, and 10 MB on the card.

**The storage may be full, blocked, or somebody else's.** Only `save.ts` touches
it. Two tabs meet in the better of each: the sea's record and the errands by the more
of each (`better`, `meetBooks` in `sim/errands/book.ts`), money by what each has made
and spent since (`meetLives`). What is his is read again just before anything is sold to him,
and when the page is seen again after having been hidden (`meet`, from `sim/game-state.ts` down
to the purse), and what he has bought is written down that moment: so nobody pays for a board
twice, nor with money he has spent in the other tab. Whoever sells him something new asks
`meet()` first. Which board stands in which rack at home is no sum: there whoever has moved one
last is right (`racks`), and to have looked is not to have moved. When there is no room the
photographs go first, never the money. And a page from yesterday may still be open while the new one is
out: it writes only the fields it knows, and a record with another `v` is nothing to it, so
it writes over it. What is new to keep therefore gets a key of its own, and nobody counts
`v` up without changing the key too.

**A route with `wheels` is for the moped only.** Robots, Pelle and whatever else
goes over `land.routes` on foot leave it out.

**Once more is one key, and `hud().again` is when it is there**: the name of the route he
can have again, while he runs it, for twenty seconds after, and as long as he stands by its
bell (`sim/life/runs.ts`). That holds on his board too: whoever falls in with it in his arm is
on it a second later, and the clock has stopped. In that second it floats beside him and comes
along all the same, for he has not put it down (`arrive` in `sim/roam.ts`). Out there the key was
the line-up's a moment ago, and the card that says so comes only to somebody who had come to a
gate. So whoever has only walked past a post has not run, and out on his board it is the line-up's
for him as ever: many come by sea, look about beside a flag and want the waves again. It is over
as soon as a wave has him, and at once for what had its bell before he went to sea. With no name
there R does nothing on dry feet, and is the way back to the line-up on the board and while he
swims. The key on the glass and the right stick pressed in at sea are only ever for the flag
(`back("flag")`), and Y at sea is only for the line-up. What the run was worth has been paid at
its bell. Whoever is in it with him begins again as well: Pelle by the event (`did: "again"`), a
moped by `again` of a guest.

**Who asks for something is offered under the island's own id for that spot**
(`sim/life/here.ts`), only nearer: two offers with one id are one offer. While
Pelle races, his place at the castle is empty (`errands.elsewhere`, handed to
the people in `game.ts`), and so is a chair or a tub on the wreck as long as
something of the captain's lies in it (`seat` of a find).

**An errand has an end, and the end is told.** There are four of them, and whoever
writes a fifth gives it its words too. It is handed over (`give`, `hat`, `brought` in
`sim/errands/index.ts`), also when nobody is there: each has a note for that, the same
money, and thanks on the phone. It is given back (`refuse`): whoever gave it tells him
once more where it goes, and only when that has been read does the key say that he
gives it back; it says so for half a second before it does it, and an hour later he
can have it again. It is forgotten at dawn (`morning`), which the cat and the cap are
not once he has them. Or it is over by the clock, as noon is. The last two are written
about: what somebody has promised to write stays in the book until the phone has taken
it (`Ways.write`, its `done`), also when the page is closed in between. And what is
offered stands on the glass for a moment after it is gone (`here.ts`), so each `use()`
asks again whether there is still something to hand over: a thumb presses twice in less
than that.

**What he has slept counts for what he carries.** A hammock moves the sun by hours in one
step (`slept`). For a thing in his bag and for whoever waits for it those are hours like all
others (`slept` in `step` of `sim/errands/index.ts`; `DAY` in `content/tune.ts` says how long
they are): the cones melt in one go, and that is told once. Everything else goes by what he
has played: when a day has been long enough to become another (`ERRANDS.rested`), what is
forgotten at dawn (`Now.slept` in the book keeps those hours apart for that), and when
somebody writes what they have promised. And what is written about today is written today or
never (`NOON.forgot`).

**Whoever has answered him is heard out** (`hears` in `sim/life/island.ts`). When somebody
says something in the step in which he has pressed the key, the key does nothing for a
second, whatever it is for, and after that it is for their next sentence. Until they are
done nothing is for sale where he stands, or until he has gone a step: at the counter the
sunglasses lie right before him. It is enough to push a `say` in that step; what is said
later, or by itself, holds up nothing.

**Who has asked for something is there to take it.** At the bath house and at the
hatch stand people without a name, who come and go as the crowd does. As long as he
has something for them one of them waits (`errands.awaited`, handed to the people in
`game.ts` beside `elsewhere`), with no more people about than before: the first place
that is given out is theirs (`sim/people/index.ts`).

**Skorpan is in the bag or on a floor.** While she is in the bag, `book.cat` is the
last dry place he stood on, and there she gets out when he goes to sea. A place that
is read from a book is looked at once: under water, in the air or in a wall it is
none, and she is on the roof of the day.

**What is on a note nobody says.** A line without a name, with a `use` of the kind
"sign" before it, is read: no mouth moves, and no voice is heard. At night the shop is
open and Barbro is not there: then `counter` in `sim/life/island.ts` takes its words
from `AWAY` (`content/feed.ts`) and not from her, and the key says so (`note` of the
`Ware`): one reads about a board one cannot pay for yet, and asks nobody.

**A prompt hides a hint** (`ui/hud.ts`). Whatever is offered where somebody is
set down hides the first thing he ought to be told, so the photo spots keep
quiet until he has gone three metres (`arrived` in `sim/life/island.ts`). A new
hint wants its words for three pairs of hands (`HINTS` in `content/copy.ts`), the
moment it is true (`sim/life/teach.ts` on land, `lesson()` in
`sim/game-state.ts` at sea), and its sort, at the top of `game-state.ts`: an
invitation, a thing he cannot do without, or one of those that help him along a
route. All others are told three times in all his visits and never again.

**What nobody could read has not been said.** The time of a hint runs only while it can
be seen. `hud.frame` answers each picture with a `Page`: whether the hint was there to be
read, and whether there is room for a name; the rules are given it as `state.page`.
Behind a card, a prompt or the clock of a barrel a hint waits, and after twelve seconds
in vain it goes and may come again later. So whatever new thing is laid over a hint has
to be in that answer. An invitation also waits for a quiet moment, never on a wave, in
the air or while he is being carried somewhere (`invitation()` in `sim/game-state.ts`),
and is the last line under the result of a ride: the card makes room for it (`lift` in
`ui/hud.ts`). What is said in other words to somebody on land is in `ASHORE`, beside
`HINTS`; it is one thing to learn. Nothing is put up that the next moment takes down
again: no hint in a tube or under a card that is leaving, and no old result in the last
two seconds before a wave. And a thing is learned when he has done it, not when it has
happened to him: a board that leaves the lip by itself has taught nobody to crouch and spring.
(An older game thought so, and wrote it down: "spring" in a save counts when "crouch" stands
there too.) That line is for the flat water, with no wave upon him, and goes when one has him.

**A wave is promised only when it will lift him.** The figure in the corner speaks of any
wave that stands up somewhere round him (`nextWave` in `sim/world.ts`). The line that says
what to do about it is another matter: it is put up when the rules have tried it out.
`lifts()` takes a copy of him, lets it go on as it is while it reads, and then point at the
beach and push, on the same sea some seconds on: somebody who acts at once, somebody who
reads for two seconds, and one who takes nearly four. It has to be true for all three, and
it is the quick one who is missed most easily: more than seven seconds before a wave nobody
holds him back yet (`waitFor`), and he runs away from it. That is a tenth of a millisecond
a step, only while a wave is on its way, and only until one that he waited for has lifted
him. Where two have gone by and neither would have had him, he is told how he gets back out
instead; what went by somewhere else does not count.

**The seconds in a tube are counted once**, by the judge (`barrel` in `sim/score.ts`). The
clock in there shows what he has (`ui/hud.ts`), rounded as on the card that says it again,
and waits while the board is in the air in there: a hop is not the end of a tube. Whoever
is told how long it was when he is out (`barrel-out`: a man with a camera asks for two
seconds) is told that figure. Only the points ask how deep it was.

**A record is one that can be read.** What is kept is finer than what the card of a ride
and the clock of a route show, and "new best" under the same figure as last time is not
believed. So a best is one when the figure that is shown is better (`ON_CARD` in
`content/copy.ts`, `clocked` in `content/routes.ts`, where the medals count by the same
tenth); what is better by less than that is kept without a word. Whoever shows a figure
finer or coarser changes it there as well. And the record that a card names has its figure
on that card: how many metres a ride was stands there only when it was the longest.

**Where he is, is the smallest circle he stands in that has a name**, whether he knows it
or not, and a larger one when he walks out into it: never one after the other on one
spot. What he picked on the map is always told, when the light is back, before anything
else, and long enough to be read: news he has had no time for, such as how the ride went
that he left for it, comes after it. What a first visit pays is paid with the name, so that
he sees what it is for. On his feet he keeps the result of a ride for three seconds at the
most, or it would stand where the name ought to.

**Money is one table** (`content/shop.ts`). Whoever changes a price, a route or how
often something pays runs
`npx tsx scripts/dyning/economy.ts --land=public/dyning/land.v1.bin`. It should
say: the first board after five to ten minutes for a beginner; the gold one after
about an hour for somebody good, and an evening or two for everybody else;
whoever does nothing earns a tenth of what somebody able does, and whoever wins
gold on the shortest route again and again less than half of it. The coins of a
route lie there however often it is run, for a krona each in the end: they are
the way, and whoever practises has to see it.

**His photographs hang on walls the town's script builds** (`content/prints.ts`);
`life.test.ts` measures whether the wall is still there.

**His hand holds the board as it is seen, not where it belongs**, all the way from
his arm to the sand (`gap` and `askew` in `render/gait/carry.ts`). So whatever sets
a board down does it within his arm, on his right if it can (`place` in
`sim/life/board.ts`), or it flies out of his hand.

**Nobody sees a board come that he has whistled for.** On land it is suddenly there, within
ten metres (`sim/life/fetch.ts`), so it has to be outside the picture: `state.camera` is where
that is taken from, and whoever takes it from somewhere else tells the rules. What stands
about and is no part of the land says so itself (`stands` of a guest: the mopeds and the
people do). In the water it is set afloat out of his sight, swims to him and keeps to his
side, where his hand reaches it, until he has taken it or has gone; to him on a pier it
comes beside that, where nothing but the sky is over the water (`bare` of a `Whistler`). A
search is one look a step, for every look is a handful of rays.

**A new move** is a clip in `moves.py` and a line in `render/gait/walk.ts`. Where the
clip has his feet and hands is only a wish: the feet go to the ground, and the hands
to what the walker says he holds. **A new top** that hangs open in front has to be
named beside `FLIES.open` in `render/skin.ts`, or its tails cannot fly; and `man.py`
leaves a ring of him inside every edge of cloth, or one looks past the neckline at the
inside of the shirt's back.

**He is always in the same part of the picture, and the words are laid round him.** On
land that is from 43 to 88 hundredths of the height of a page that lies down, and from
46 to 75 of one that stands up. `ui.test.ts` ("he, on the page") holds the stylesheet
against the camera: run it when `render/follow.ts` stands somewhere else. Words over the
picture have an edge and not a box (`--dy-small-dark` in `dyning.css`): a box, or a
larger shade, looks like smoke before a white wall.

**Who makes room for whom** (`ui/room.ts`). Everything that is written on the picture has
its place in the stylesheet, and on a small page two of those can be the same one. They are
read in an order (`READ`), what somebody says before all the rest: what would lie on
something that is read before it steps back (`data-back`) for as long as that stands, and
its time stands still, for nobody has read it. Whatever else says with `data-at` that it is
there never steps back, and a line goes round it. The card at the lower left gives up only
the rows the thumb's own key stands on, from below (`data-bare`), so that a score is the last
to go. With keys there is one line for what they do, and at sea that makes way itself: over a
card that reaches the middle of the page, or beside it (`clear`). Round all of that goes the
mark of the next gate as well (`along`),
and where that is a ring round the gate itself the ring goes pale on a word. Look at a new one
with left hands as well: on a phone that lies down their keys reach up to where the words are,
and those stand on the other side of him then ("the other way round" in `dyning.css`). On the
chart it is a name that makes way (`makeWay` in `ui/chart-plan.ts`), for him, for a door and
for where somebody waits: a new mark goes in there too. The flags of the routes come last of
all: each is drawn as near to its post as it can be told from the others with nothing written
under it, at most `FLAG.aside` away. Where one of them finds no such place the chart has none,
and his phone then says that it is the small map that shows them (`PHONE.moreRoutes`). His
pictures hang, on an upright page, in the corner of the clock and of the key for once more:
under what is there when they are laid down (`data-print`), and there they stay. One that hung
there before the clock goes for it.

**A thumb beside another thumb sends no click.** While one is on its stick a phone gives
the other a `pointerdown` and a `pointerup`, and that is all. So a button on the glass has
its press from `onTap` (`ui/tap.ts`), as the small map does, or from the first touch when
it has to be quick, as the key for once more does (`ui/afoot.ts`). In a panel there is no
stick, and a click is enough, but for what closes the chart: it opens under the free thumb,
and the other one may not have left its stick yet (`useTap`). Two quick taps are one press
there: a slow page hears of the second when the chart is up already, and goes by when it was.

**What is measured on the page is measured again when the page takes another shape**, not
only when it takes another size: the chart lies in three ways (`data-shape`), and in the
middle of a turn of the phone the words still lie where they lay before. It was a page
without an island (`test/dyning/turned.test.ts`).

**The door can be asked before the game is there** (`wish` in `ui/door.tsx`): nothing in
it may take for granted that a press opens at once. It opens by itself after twenty
seconds, and those are seconds in which somebody could see it (`stands`): a tab in the
back or a shut lid begins them again.

**A tree stands with its whole foot in the hill.** A new model with a trunk needs its
row in `FEET` (`render/planting.ts`), or it stands on its toes on every slope. And
`big_leaf` is one leaf: a plant of five is `leafy()` in `mountain.py`.

**What is hard has to be where one sees it.** A deck or a roof whose hard floor is wider
than itself lets him stand on air, and a path (`d.walk`) that leads into another district
may end at that one's wall: walk its line at the height of his chest through what is hard.

**A corner that lies exactly on another face gets no light.** Every step of a stair
between two cheeks came out black. `d.inward = 0.05` right after `District(...)`
in a district's script looks for the light a hand's breadth inside, and
`d.glare = 2.6` keeps a wall beside a lantern from burning out to white by night
(`kit.py`; both towns set both).

**The earth comes up through the stone** where a pad in `content/grading.ts` ends too
soon: heights lie three metres apart and are drawn smoothed, so it has to reach a
whole cell past what is to stay clear. The table first, then the districts (each works
the ground out anew), then the packing. And whatever ends over falling ground wants a
wall under it, down to the hill.

**After a street has changed**: `run-routes.ts --only` with the routes that go through it,
and `people.test.ts` with the new island (`DYNING_LAND`), which says who stands in a wall.

**A pane of `#ffffff` is looked through** by day as well, so something has to stand behind
it; any other colour is a dark room by day and may be lit by night. The windows of a
house in `town_high.py` are counted from left to right as one sees that side from
outside.

**The sound.** Nothing is fetched for it before the sea is drawn, and nothing
sounds before the first press. Unpacked it may take 52 MB on a desk and 31 on a
phone (`ROOM` and `ROOM_LOW` in `audio/library.ts`): what nobody needs is let go,
and comes back from the file that was kept. What a phone wants in one place has to
fit into that, or something stays silent there and nobody notices: `wanted()` in
`audio/audio.ts` says what it is, and the test "have room for all of them unpacked"
adds it up. A longer recording, or one more, goes into those sums. There is a cap on how much sounds at
once (`MAX_VOICES` in `audio/voices.ts`; notes that are laid ahead count from when
they begin); a new kind of sound asks for a voice there and nowhere else. What
the surf sounds like is read off the same sea the board rides on (`audio/hear.ts`),
so nothing about a wave is written down a third time for the ear. A radio one
hears has to stand where one sees it: `SETS` in `audio/radio.ts`, and the prop in
the town's script.

**The suites.** `npx vitest run test/dyning` takes some minutes; `spray` and
`rules` are the slow ones. The parts that need the packed island are skipped
where `public/dyning/land.v1.bin` is missing: `evening` (a player who presses
everything at once for an evening, at every rate a screen has), `life`, `guide`
(somebody new through each of the two doors, and what the page says to him: `page.ts`
is as much of a browser as its words need), `people` and `errands`; all but `life` and
`guide` take another one with `DYNING_LAND=FILE`. Whoever changes hours in
`content/people.ts` or the name of a spot sees in `errands` who is no longer where
somebody looks for him.

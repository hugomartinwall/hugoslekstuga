/**
 * the recorded sounds of dyning: a real sea, real birds and real insects,
 * cut and polished with ffmpeg into the few small files the game plays.
 *
 *   node scripts/dyning/sound.mjs RAW_DIR ONESHOT_DIR [OUT_DIR]
 *
 * RAW_DIR holds waves, birds, wind, summer-night and stream (.ogg), and
 * ONESHOT_DIR the short sounds (.mp3). who recorded them, and on what terms,
 * is in public/dyning/sound/credits.txt.
 *
 * without OUT_DIR the files go where the game loads them from, and the table
 * that says what is where (lib/dyning/audio/recordings.ts) is written along
 * with them, so the two cannot drift apart. with OUT_DIR both land there and
 * the game is left alone.
 *
 *   --keep=DIR         leave the unpacked sound there, to be looked at
 *   --only=shore,roar  make just these. needs an OUT_DIR, writes no table
 *
 * the same recordings and the same ffmpeg give the same bytes every time.
 */
import { spawnSync } from "node:child_process";
import { copyFileSync, existsSync, mkdirSync, mkdtempSync, rmSync, statSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { basename, dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const HOME = resolve(dirname(fileURLToPath(import.meta.url)), "../..");
const SHIP = join(HOME, "public/dyning/sound");
const TABLE = join(HOME, "lib/dyning/audio/recordings.ts");

const args = process.argv.slice(2);
const option = (name) => args.find((a) => a.startsWith(`--${name}=`))?.slice(name.length + 3);
const [rawDir, shotDir, outDir] = args.filter((a) => !a.startsWith("--")).map((p) => resolve(p));
const only = option("only")?.split(",");
const wanted = (name) => !only || only.includes(name);
if (!rawDir || !shotDir || (only && !outDir)) {
  console.error("node scripts/dyning/sound.mjs RAW_DIR ONESHOT_DIR [OUT_DIR] [--keep=DIR] [--only=shore,roar (with an OUT_DIR)]");
  process.exit(1);
}
const keep = option("keep");
const work = keep ? resolve(keep) : mkdtempSync(join(tmpdir(), "dyning-sound-"));
mkdirSync(work, { recursive: true });

// ── ffmpeg ─────────────────────────────────────────────────────────────

/** what all the work is done at. the packed files have their own rates. */
const RATE = 44100;
const n = (seconds, rate = RATE) => Math.round(seconds * rate);

/** arguments go as a list, never through a shell, so no file name can turn into a command. */
function run(tool, list, encoding = "utf8") {
  const r = spawnSync(tool, list, { encoding, maxBuffer: 1 << 29 });
  if (r.error) throw r.error;
  if (r.status !== 0) throw new Error(`${tool} ${list.join(" ")}\n${String(r.stderr).slice(-3000)}`);
  return r;
}
const QUIET = ["-hide_banner", "-nostdin", "-nostats"];
const ffmpeg = (...list) => run("ffmpeg", [...QUIET, "-v", "error", "-y", ...list]);

/**
 * run a graph over some files and keep what comes out as 32 bit float, so
 * nothing on the way can clip or be rounded off. a file is a path, or
 * [path, from, to] for a piece of one.
 */
function render(name, files, graph) {
  const out = join(work, `${name}.wav`);
  const inputs = files.flatMap((f) => (Array.isArray(f) ? ["-ss", f[1].toFixed(4), "-t", (f[2] - f[1]).toFixed(4), "-i", f[0]] : ["-i", f]));
  ffmpeg(...inputs, "-filter_complex", graph.join(";"), "-map", "[out]", "-c:a", "pcm_f32le", "-ar", String(RATE), out);
  return out;
}

/**
 * loudness (lufs), its range (lu), the highest sample and the highest point
 * between samples (db), and the loudest 400 ms (lufs). a sound shorter than
 * that needs some silence after it to be measured at all.
 */
function measure(file, silence = 0) {
  const { stderr } = run("ffmpeg", [...QUIET, "-i", file, "-af", `${silence ? `apad=pad_dur=${silence},` : ""}ebur128=peak=true+sample`, "-f", "null", "-"]);
  const end = stderr.slice(stderr.lastIndexOf("Summary:"));
  const read = (re) => Number(end.match(re)?.[1] ?? Number.NaN);
  return {
    lufs: read(/I:\s+(-?[\d.]+) LUFS/),
    range: read(/LRA:\s+(-?[\d.]+) LU/),
    sample: read(/Sample peak:\s+Peak:\s+(-?[\d.]+)/),
    peak: read(/True peak:\s+Peak:\s+(-?[\d.]+)/),
    loudest: Math.max(...[...stderr.matchAll(/ M:\s*(-?[\d.]+)/g)].map((m) => Number(m[1]))),
  };
}

/** a packed file as the browser will have it: bare samples, left and right by turns. */
function unpack(file, channels, rate) {
  const { stdout } = run("ffmpeg", [...QUIET, "-v", "error", "-i", file, "-f", "f32le", "-ac", String(channels), "-ar", String(rate), "-"], "buffer");
  return new Float32Array(stdout.buffer.slice(stdout.byteOffset, stdout.byteOffset + stdout.length));
}

// ── words the recipes are written in ───────────────────────────────────

/** play the tape slower or faster. the pitch goes with it, on purpose: that is what makes a one metre wave sound like a big one. */
const tape = (speed) => `asetrate=${Math.round(RATE * speed)},aresample=${RATE}:resampler=soxr:precision=28`;
/** cut off what is under f, steeply (24 db an octave). */
const above = (f) => `highpass=f=${f}:p=2,highpass=f=${f}:p=2`;
const below = (f) => `lowpass=f=${f}:p=2,lowpass=f=${f}:p=2`;
/** 0 is mono, 1 is as it was, more is wider. */
const wide = (w) => {
  const [same, other] = [(1 + w) / 2, (1 - w) / 2].map((v) => v.toFixed(3));
  return `pan=stereo|c0=${same}*c0+${other}*c1|c1=${other}*c0+${same}*c1`;
};
const SWAP = "pan=stereo|c0=c1|c1=c0";
const MONO = "pan=mono|c0=0.5*c0+0.5*c1";
/** a slow hand on the fader: quiet stretches come up a little, loud ones go down a little, too slowly to be heard moving. */
const ride = (over, ratio, up, down) => `acompressor=threshold=${over}dB:ratio=${ratio}:attack=${up}:release=${down}:knee=6:detection=rms`;
/** bring everything to one level, looking both ways in time, so it rises before a loud part does and nothing pumps. */
const level = (frame, count, most, rms) => `dynaudnorm=f=${frame}:g=${count}:p=0.98:m=${most}:r=${rms}:c=0:b=1`;
/** keep the first `seconds`, with soft edges so that neither end clicks. */
const edges = (seconds, rise, fall) =>
  `atrim=0:${seconds},afade=t=in:d=${rise}:curve=hsin,afade=t=out:st=${(seconds - fall).toFixed(3)}:d=${fall}:curve=hsin`;

/**
 * the filter that takes noise off learns it from a piece where nobody sings.
 * that piece is put in front, and cut away again with the 1102 samples the
 * filter is late. `strength` stays low: a floor that is turned down is
 * quiet, one that is taken away leaves holes that ring.
 */
const hush = (strength, print) =>
  `asendcmd=c='0.02 afftdn@hush sn start; ${(print - 0.05).toFixed(2)} afftdn@hush sn stop',` +
  `afftdn@hush=nr=${strength}:nf=-60:rf=-72:ad=0.3:gs=12,atrim=start_sample=${n(print) + 1102},asetpts=PTS-STARTPTS`;

/**
 * drops and pebbles tick close to the microphone. a tick is not loud, it is
 * loud for where it is, so a plain limiter goes past it. the top is copied and
 * the copy made even: in it every tick stands up. that copy then holds the
 * real one down for the few milliseconds a tick lasts. the real one waits
 * 0.3 ms, so the hand is there first, and what is under 2.5 khz waits along.
 */
const calm = (chain) => [
  `${chain},acrossover=split=2500:order=4th[low][top]`,
  "[top]asplit=2[real][even]",
  "[even]dynaudnorm=f=120:g=5:p=1:m=100:r=0.02:c=0:b=1[key]",
  "[real]adelay=delays=13S:all=1[late]",
  "[late][key]sidechaincompress=threshold=0.075:ratio=20:attack=0.05:release=8:detection=peak:knee=1.5:makeup=1:link=maximum[held]",
  "[low]adelay=delays=13S:all=1[along]",
  "[along][held]amix=inputs=2:normalize=0[out]",
];

/** pieces of one file, [from, to, db up], laid end to end. they overlap by `lap` at equal power, so what does not repeat keeps its level. */
function splice(name, file, pieces, lap, after) {
  const graph = pieces.map(([, , up], i) => `[${i}:a]volume=${up}dB[p${i}]`);
  let last = "p0";
  for (let i = 1; i < pieces.length; i++) {
    graph.push(`[${last}][p${i}]acrossfade=ns=${n(lap)}:c1=qsin:c2=qsin[x${i}]`);
    last = `x${i}`;
  }
  return render(name, pieces.map(([a, b]) => [file, a, b]), [...graph, `[${last}]${after}[out]`]);
}

/** make a loop: what runs on past `seconds` is laid over the beginning, one fading out as the other fades in. */
function fold(name, file, seconds, lap, after = "anull") {
  const graph = [`[0:a][1:a]acrossfade=ns=${n(lap)}:c1=qsin:c2=qsin,${after}[out]`];
  return { seconds, file: render(name, [[file, seconds, seconds + lap], [file, 0, seconds]], graph) };
}

/** what a place answers: noise that dies away, duller than what woke it, and another one for each ear. used with afir. */
function answer(name, { fade, late, dull, seed }) {
  const ear = (s) =>
    `anoisesrc=r=${RATE}:c=white:d=${(fade * 7).toFixed(2)}:s=${s}:a=0.5,asetnsamples=n=128,` +
    `volume='exp(-t/${fade})*(1-exp(-t/0.05))':eval=frame,highpass=f=450:p=2,lowpass=f=${dull}:p=2`;
  return render(name, [], [`${ear(seed)}[l]`, `${ear(seed + 1)}[r]`, `[l][r]join=inputs=2:channel_layout=stereo,adelay=${late}:all=1,volume=0.12[out]`]);
}
/** only the answer comes out, not what was sent. */
const AFIR = "afir=dry=1:wet=1:gtype=none:irgain=1";

// ── the sea ────────────────────────────────────────────────────────────

/** two minutes, nearly, of small waves on a beach. cleaned once, for everything that is made of them. */
function cleanSea() {
  return render("sea", [join(work, "waves.wav")], calm(
    [
      // under 45 hz there is wind on the microphone and engines, and no wave this small gets down there.
      "[0:a]highpass=f=45:p=2",
      // boats pass. three of their notes stand clear of the surf: a notch 4 or 5 hz wide takes the note and leaves the water.
      "bandreject=f=90.2:width_type=h:w=4",
      "bandreject=f=267.3:width_type=h:w=5",
      "bandreject=f=269.6:width_type=h:w=5",
      // the right side has 3 to 5 db more bass than the left, and the sea would lean.
      "lowshelf=f=450:g=-4.5:c=FR",
      // the sharpest ticks are redrawn from what is around them. the rest are held down after this.
      "adeclick=w=55:o=75:a=2:t=4:b=2",
      // the level falls 3 db too much at 8 khz. slowed to half it would do so at 4 khz, where the ear is keenest.
      "highshelf=f=8300:t=q:w=1:g=3",
    ].join(","),
  ));
}

/** a stream over stones. as it is there are drops in it that tick, and in a loop one hears them come round again. the plops stay. */
const cleanStream = () => render("water", [join(work, "stream.wav")], calm("[0:a]anull"));

/** where in it a wave is breaking, and how loud it is there (lufs). the rest is water running back. */
const BREAKS = [
  [8.15, 9.5, -20], [13.05, 14.25, -20.4], [16.2, 17.3, -23.1], [17.85, 18.85, -22.6], [30.25, 31.3, -20.5],
  [36.6, 37.4, -22.5], [42.65, 43.6, -23.1], [51.85, 52.85, -21.8], [57.42, 58.2, -21.4], [71.5, 72.5, -21.2],
  [82.8, 83.5, -23.1], [84.45, 85.7, -22.6], [86.15, 88.2, -18.7], [88.45, 90.15, -21.1], [92.6, 93.95, -19.8],
  [102.5, 103.6, -21.5], [104.3, 105.25, -20.1], [106.9, 108.05, -21.3], [109.55, 110.4, -22.4], [112.4, 113.3, -21.9],
  [114.65, 115.85, -20.7], [10.5, 11.3, -22.9], [69.2, 70.5, -25.1], [81, 81.75, -23.6], [91.4, 92.2, -23.1],
];
/** some of them in some order, all brought to one loudness. */
const breaks = (...order) => order.map((i) => [BREAKS[i][0], BREAKS[i][1], Number((-20 - BREAKS[i][2]).toFixed(1))]);

/** surf breathing on the beach, and behind it the reef. */
function shore() {
  const seconds = 48, lap = 2.4;
  // the best stretch: no engine near, waves of all sizes. as it is, one comes every two or three seconds, and that is a
  // pond. at three quarters of the speed they are half as high again and take their time.
  // the fader is ridden slowly, so the lulls are still there but the game can play the file quietly without losing them.
  // then a little less at 3 khz, where a small wave hisses and an ear gets tired, and a little less on top.
  const near = render("shore-near", [[sea, 76.4, 117.3]], [
    `[0:a]${tape(0.78)},${ride(-27, 1.7, 300, 1500)},equalizer=f=3300:t=q:w=0.6:g=-2.5,highshelf=f=7000:g=-3,${wide(1.25)}[out]`,
  ]);
  // another stretch, at under half speed and with the top gone, is the swell on the reef a few hundred metres out.
  // left and right change places so the two never lean the same way.
  const reef = render("shore-reef", [[sea, 2.2, 24.4]], [
    `[0:a]${SWAP},${tape(0.42)},highpass=f=50:p=2,lowpass=f=1000:p=1,lowpass=f=2600:p=2,${ride(-30, 1.8, 400, 1800)},${wide(1.5)}[out]`,
  ]);
  const both = render("shore-both", [near, reef], ["[1:a]volume=-1dB[far]", "[0:a][far]amix=inputs=2:normalize=0:duration=shortest[out]"]);
  return fold("shore", both, seconds, lap);
}

/**
 * the body of a thirteen metre wave, close, and steady: the game turns it up
 * and down with the real wave. so there is no swell in it. it is made only of
 * the moments when a wave breaks, each brought to the same loudness.
 */
function roar() {
  const seconds = 34, lap = 2.5;
  // everything low is made on its own further down, so here it goes: slowed, it would only be boats.
  const dry = render("roar-dry", [sea], [`[0:a]${above(140)}[out]`]);
  // half speed: twice as deep, twice as slow, and by ear a wave four times as high.
  const body = splice("roar-body", dry, breaks(12, 1, 17, 24, 4, 8, 14, 3, 21, 20, 0, 13, 16, 5, 18, 10, 15, 7, 9, 23, 19, 2, 11, 6, 22), 0.3, `${tape(0.5)},${wide(1.6)}`);
  // the same breaks in another order, slower still, left for right: no single splash is ever alone.
  const deep = splice("roar-deep", dry, breaks(14, 20, 11, 0, 15, 9, 12, 2, 4, 19, 13, 17, 6, 1, 16, 7, 18, 3, 8, 10, 5), 0.3, `${SWAP},${tape(0.41)},${wide(1.6)}`);
  // the weight. at a quarter of the speed the water's own 160 to 360 hz lies at 40 to 90 hz, where a big wave is felt.
  // turning up what the recording has down there would turn up engines. it is nearly mono, as low sound is,
  // and there are two of them so that when one takes a breath the other does not.
  const weight = (name, order, speed, side) =>
    splice(name, dry, order, 0.35, `${side}${tape(speed)},lowpass=f=120:p=2,lowpass=f=170:p=2,${wide(0.7)},${level(700, 5, 8, 0.08)}`);
  const low1 = weight("roar-low1", breaks(12, 14, 0, 16, 1, 20, 13, 4, 9, 17), 0.25, "");
  const low2 = weight("roar-low2", breaks(20, 13, 4, 12, 17, 9, 0, 14, 16, 1, 15, 7), 0.29, `${SWAP},`);
  // slowed to half, the spray has come down and left the top thin. a copy that is slowed less fills it in, top only.
  const spray = splice("roar-spray", dry, breaks(4, 16, 19, 8, 24, 1, 12, 9, 20, 7, 0, 22, 15, 17, 14, 5, 21, 11, 3, 18, 13, 6, 23, 10, 2), 0.2, `${tape(0.57)},highpass=f=2500:p=2,${wide(1.25)}`);
  // the second body stays well under the first. any louder, and the two add up to plain noise: it is the lumps in it that
  // make it water. the weight may be lifted now, it is all sea.
  const lift = "equalizer=f=52:t=q:w=0.8:g=3.5";
  const all = render("roar-all", [body, deep, low1, low2, spray], [
    "[1:a]volume=-6dB[b]", `[2:a]volume=-1dB,${lift}[c]`, `[3:a]volume=-1dB,${lift}[d]`, "[4:a]volume=-3dB[e]",
    "[0:a][b][c][d][e]amix=inputs=5:normalize=0:duration=shortest[out]",
  ]);
  return fold("roar", all, seconds, lap);
}

/** foam: the fizz under the board and on the walls of the barrel. only the top, and always the same. */
function hiss() {
  const seconds = 20, lap = 2;
  // the breaks again, for the rush of it.
  const top = render("hiss-top", [sea], [`[0:a]${above(3600)}[out]`]);
  const white = splice("hiss-white", top, breaks(4, 16, 19, 8, 24, 1, 12, 9, 20, 7, 0, 22, 15, 17, 14, 5, 21, 11, 3, 18, 13, 6, 23, 10, 2), 0.2, `${tape(0.88)},${wide(1.2)}`);
  // and a stream, for the bubbles: running water has far more of them than surf, and they are what makes it wet and not wind.
  // two stretches of it, one slower, so that they never line up.
  const fine = render("hiss-fine", [[water, 20, 46]], [`[0:a]${above(3400)},highshelf=f=9000:g=2,volume=18dB[out]`]);
  const round = render("hiss-round", [[water, 62, 81]], [`[0:a]${above(3400)},${SWAP},${tape(0.72)},volume=16dB[out]`]);
  const all = render("hiss-all", [white, fine, round], ["[0:a][1:a][2:a]amix=inputs=3:normalize=0:duration=shortest[out]"]);
  return fold("hiss", all, seconds, lap);
}

// ── the island ─────────────────────────────────────────────────────────

/** birds without the road behind them and the insects in front. */
function cleanBirds() {
  return render("birds-clean", [join(work, "birds.wav")], [
    [
      // under 250 hz it rumbles as a road does, and from there to 800 is only noise. the lowest bird is at 1 khz.
      "[0:a]highpass=f=420:p=2",
      above(760),
      // insects buzz at 4.85 khz and an octave up all the way through. they are dipped to the level around them, not cut out.
      "equalizer=f=4850:t=h:w=620:g=-9",
      "equalizer=f=4850:t=h:w=230:g=-11",
      "equalizer=f=9760:t=h:w=400:g=-6[out]",
    ].join(","),
  ]);
}
/** two seconds in which nobody sings: what the birds' noise sounds like. */
const REST = [111.65, 113.6];

/** birds in a green valley, some way off. */
function day() {
  const seconds = 50, lap = 2.4;
  const quiet = (name, from, to, after) =>
    render(name, [[birds, ...REST], [birds, from, to]], [`[0:a][1:a]concat=n=2:v=0:a=1,${hush(16, REST[1] - REST[0])},${after}[out]`]);
  // in the first 45 seconds a bird rattles right at the microphone and there is a thud, so neither layer starts there.
  // the noise goes down before the birds are evened out. the other way round it would breathe between them.
  const front = quiet("day-front", 71.95, 71.95 + seconds + lap + 0.2, "acompressor=threshold=-36dB:ratio=2.6:attack=6:release=400:knee=8:detection=rms,highshelf=f=7000:g=-3,lowpass=f=12000:p=2");
  // a second flock over the ridge. a whole tone lower they are other birds, and still in tune with the first.
  const down = 0.8909;
  const far = quiet("day-far", 46.4, 46.4 + (seconds + lap + 0.4) * down, `${SWAP},${tape(down)},acompressor=threshold=-36dB:ratio=3:attack=6:release=500:knee=8:detection=rms,lowpass=f=4200:p=1`);
  // distance is mostly echo: the far ones are nearly all of it.
  const valley = answer("valley", { fade: 0.34, late: 55, dull: 3800, seed: 11 });
  const all = render("day-all", [front, far, valley], [
    "[0:a]asplit=2[a][a2]", "[1:a]asplit=2[b][b2]",
    "[a2]volume=-9dB[a3]", "[b2]volume=-7dB[b3]", "[a3][b3]amix=inputs=2:normalize=0:duration=shortest[sent]",
    `[sent][2:a]${AFIR}[echo]`, "[b]volume=-6dB[b1]",
    `[a][b1][echo]amix=inputs=3:normalize=0:duration=shortest,${wide(0.8)}[out]`,
  ]);
  return fold("day", all, seconds, lap);
}

/** insects on a warm night. */
function night() {
  const seconds = 32, lap = 2.4;
  // over 6 khz there is only what an earlier packing left of it.
  const clean = render("night-clean", [join(work, "summer-night.wav")], [`[0:a]${above(300)},${below(6500)}[out]`]);
  // one cricket at its own pitch pierces. three slower ones are a warm night, and the speeds are chosen so that they sit on
  // b, f sharp and d: the notes the music rests on when it is dark. each has its own place, and starts elsewhere in the tape.
  // the highest is kept under the next one: it is at 4 khz, where nothing has to be loud to be heard.
  // under each of them is the noise of the tape and nothing else, so it goes. the lowest sings at 2350 hz.
  const cricket = (name, from, speed, left, right, up) =>
    render(name, [[clean, from, from + (seconds + lap + 0.2) * speed]], [`[0:a]${tape(speed)},${above(1600)},pan=stereo|c0=${left}*c0|c1=${right}*c0,volume=${up}dB[out]`]);
  const grove = answer("grove", { fade: 0.2, late: 18, dull: 5200, seed: 21 });
  const all = render("night-all", [cricket("night-b", 0.8, 0.9125, 0.95, 0.5, -4), cricket("night-f", 22.8, 0.6836, 0.45, 0.9, -2), cricket("night-d", 6.2, 0.5426, 0.85, 0.55, -6), grove], [
    "[0:a][1:a][2:a]amix=inputs=3:normalize=0:duration=shortest,asplit=2[dry][send]", "[send]volume=-7dB[sent]", `[sent][3:a]${AFIR}[echo]`,
    // and a soft cut over all of it, as leaves would do.
    "[dry][echo]amix=inputs=2:normalize=0:duration=shortest,lowpass=f=6000:p=1[out]",
  ]);
  return fold("night", all, seconds, lap);
}

/** wind past the ears. */
function wind() {
  const seconds = 12.3, lap = 2;
  // it is one gust, so it is brought to one level. an insect sings at 8.3 khz, and there is no wind up there to miss.
  const flat = render("wind-flat", [join(work, "wind.wav")], [`[0:a]highpass=f=40:p=2,${below(6200)},atrim=start_sample=${n(0.3)}:end_sample=${n(14.65)},asetpts=PTS-STARTPTS,${level(500, 7, 12, 0.05)}[out]`]);
  const one = fold("wind-one", flat, seconds, lap);
  // both sides are nearly the same. so the same wind, half a loop later, is added on one side and taken away on the other:
  // that is wide, and it is gone without a trace on a phone with one speaker.
  const half = seconds / 2;
  const file = render("wind", [one.file, [one.file, half, seconds], [one.file, 0, half]], [
    `[1:a][2:a]concat=n=2:v=0:a=1,${MONO},pan=stereo|c0=c0|c1=-1*c0,highpass=f=120:p=1,volume=-4dB[side]`,
    "[0:a][side]amix=inputs=2:normalize=0[out]",
  ]);
  return { seconds, file };
}

/** fresh water, falling a little. */
function brook() {
  const seconds = 20, lap = 2;
  const clean = render("brook-clean", [water], [`[0:a]${above(230)}[out]`]);
  // the stream as it is, and under it the same at 0.6 of the speed: more water, falling further.
  const near = render("brook-near", [[clean, 120, 120 + seconds + lap + 0.2]], ["[0:a]anull[out]"]);
  const under = render("brook-under", [[clean, 22, 22 + (seconds + lap + 0.4) * 0.6]], [`[0:a]${SWAP},${tape(0.6)},volume=-1dB[out]`]);
  const both = render("brook-both", [near, under], ["[0:a][1:a]amix=inputs=2:normalize=0:duration=shortest,highshelf=f=6000:g=-2[out]"]);
  return fold("brook", both, seconds, lap);
}

// ── one at a time ──────────────────────────────────────────────────────

/**
 * the short sounds, in the order they lie in the file. `ear` is how loud each
 * should be heard beside the loops: its loudest 400 ms, in lufs, where the
 * roar is -20. all are mono, because the game decides where they are: it
 * sends them through a panner, and that is how loud they are measured to be.
 */
function shots() {
  const mp3 = (k) => join(shotDir, `${k}.mp3`);
  const from = (a, b) => `atrim=${a}:${b},asetpts=PTS-STARTPTS`;
  /** a short rest, again and again until it is long enough to learn noise from. */
  const again = (a, b, times) => `${from(a, b)},aloop=loop=${times - 1}:size=${n(b - a)}`;
  /** the drop of splash-4 further down the scale: the hollow that closes behind something big. */
  const hollow = (speed, seconds) => `${above(260)},${from(0.088, 0.17)},${tape(speed)},lowpass=f=900:p=2,${edges(seconds, 0.006, seconds * 0.6)}`;
  const bird = (a, b, speed, seconds) => ({
    files: [[birds, ...REST], [birds, a, b]],
    graph: [`[0:a][1:a]concat=n=2:v=0:a=1,${hush(14, REST[1] - REST[0])},${MONO},${speed === 1 ? "anull" : tape(speed)},lowpass=f=9500:p=1,${edges(seconds, 0.04, 0.45)}[out]`],
  });
  /**
   * something goes by: one break of the sea, played fast. its low part is
   * first in and last out, its top a flash in the middle. each part is
   * [when it is there, rise, fall, db up].
   */
  const pass = (a, b, speed, seconds, low, mid, top) => {
    const part = (k, [at, rise, fall, up]) =>
      `[${k}]atrim=0:${seconds},afade=t=in:st=${(at - rise).toFixed(3)}:d=${rise}:curve=hsin,afade=t=out:st=${at}:d=${fall}:curve=hsin,volume=${up}dB[${k}2]`;
    return {
      files: [[sea, a, b]],
      graph: [`[0:a]${MONO},${above(150)},${tape(speed)},acrossover=split=700 3000:order=4th[l][m][t]`, part("l", low), part("m", mid), part("t", top), "[l2][m2][t2]amix=inputs=3:normalize=0[out]"],
    };
  };
  return {
    // gulls. under their voices is only wind and sea, and the game has its own.
    "gull-1": {
      ear: -30,
      files: [mp3("seagull-1")],
      graph: [`[0:a]${above(800)},lowpass=f=7500:p=2,asplit=2[a][b]`, `[a]${again(3.62, 3.8, 6)}[rest]`, `[rest][b]concat=n=2:v=0:a=1,${hush(10, 1.08)},${edges(2.68, 0.03, 0.1)}[out]`],
    },
    "gull-2": {
      ear: -30,
      files: [mp3("seagull-3")],
      graph: [`[0:a]${above(720)},lowpass=f=7500:p=2,asplit=2[a][b]`, `[a]${again(0.475, 0.605, 9)}[rest]`, `[rest][b]concat=n=2:v=0:a=1,${hush(12, 1.17)},${edges(1.15, 0.05, 0.3)}[out]`],
    },
    "gull-3": { ear: -30, files: [mp3("seagull-4")], graph: [`[0:a]${above(700)},lowpass=f=9000:p=1,${from(0.06, 0.84)},${edges(0.76, 0.03, 0.22)}[out]`] },
    // the last one is far out: lower, duller, longer.
    "gull-4": { ear: -35, files: [mp3("seagull-2")], graph: [`[0:a]${above(900)},${tape(0.74)},lowpass=f=5000:p=2,lowpass=f=7000:p=2,${edges(1.8, 0.04, 0.5)}[out]`] },

    // splashes, from a drop to the whole lip coming down.
    "splash-1": { ear: -38, files: [mp3("splash-4")], graph: [`[0:a]${above(260)},${from(0.07, 0.22)},${edges(0.14, 0.006, 0.07)}[out]`] },
    "splash-2": { ear: -36, files: [mp3("splash-1")], graph: [`[0:a]${above(200)},${from(0.02, 0.14)},${tape(0.8)},${edges(0.13, 0.008, 0.05)}[out]`] },
    "splash-3": { ear: -30, files: [mp3("splash-5")], graph: [`[0:a]${above(120)},${tape(0.9)},${edges(0.66, 0.004, 0.2)}[out]`] },
    "splash-4": {
      ear: -26,
      files: [mp3("splash-2"), mp3("splash-4")],
      graph: [`[0:a]${above(110)},${tape(0.74)}[a]`, `[1:a]${hollow(0.34, 0.23)},volume=-10dB,adelay=25[b]`, `[a][b]amix=inputs=2:normalize=0,${edges(0.78, 0.004, 0.3)}[out]`],
    },
    "splash-5": { ear: -22, files: [mp3("splash-3")], graph: [`[0:a]${above(70)},${edges(2.2, 0.01, 0.6)}[out]`] },
    // no collection has this one. it is the biggest break of the recording at half speed, its weight at a quarter, and drops on
    // top. it has to be the loudest thing there is without a peak that sticks out, so the peaks are held.
    "splash-6": {
      ear: -17,
      files: [[sea, 86.62, 89.2], [sea, 86.72, 87.87], mp3("splash-3")],
      graph: [
        `[0:a]${MONO},${above(130)},${tape(0.55)},atrim=0:4,afade=t=in:d=0.04:curve=hsin,afade=t=out:st=1.2:d=2.8:curve=qua[a]`,
        `[1:a]${MONO},${above(130)},${tape(0.25)},lowpass=f=130:p=2,lowpass=f=170:p=2,afade=t=in:d=0.03:curve=hsin,afade=t=out:st=0.5:d=3:curve=qua,volume=7dB[b]`,
        `[2:a]${above(700)},${tape(0.7)},volume=-9dB,adelay=60[c]`,
        `[a][b][c]amix=inputs=3:normalize=0,alimiter=limit=0.42:attack=2:release=60:level=disabled:latency=1,${edges(3.9, 0.004, 0.5)}[out]`,
      ],
    },

    // bubbles, for a head under water.
    "bubbles-1": { ear: -32, files: [mp3("bubbles-2")], graph: [`[0:a]${above(130)},${edges(0.55, 0.01, 0.15)}[out]`] },
    "bubbles-2": { ear: -30, files: [mp3("bubbles-1")], graph: [`[0:a]${above(110)},${from(0.03, 2.28)},${edges(2.2, 0.03, 0.35)}[out]`] },
    "bubbles-3": { ear: -30, files: [mp3("bubbles-1")], graph: [`[0:a]${above(110)},${from(2.36, 4.36)},${tape(0.85)},${edges(2.3, 0.05, 0.4)}[out]`] },

    // three phrases from one bird, near. the first is a tone lower than it was sung: that puts it in the game's key.
    "bird-1": { ear: -30, ...bird(104.02, 105.8, 0.8909, 1.8) },
    "bird-2": { ear: -30, ...bird(120.2, 122, 1, 1.65) },
    "bird-3": { ear: -30, ...bird(94.42, 96.1, 1, 1.5) },

    // frogs, for the night. their recordings whistle at 5 khz, and no frog does.
    "frog-1": { ear: -33, files: [mp3("frog-3")], graph: [`[0:a]${above(250)},${below(3400)},${edges(0.42, 0.01, 0.12)}[out]`] },
    "frog-2": { ear: -33, files: [mp3("frog-1")], graph: [`[0:a]${above(250)},${below(3400)},${edges(0.6, 0.01, 0.2)}[out]`] },

    // the board cuts across: a quick one and a long one.
    "whoosh-1": { ear: -28, ...pass(57.25, 58.9, 1.7, 0.95, [0.36, 0.36, 0.56, 2], [0.4, 0.34, 0.42, 0], [0.42, 0.24, 0.3, 1]) },
    "whoosh-2": { ear: -25, ...pass(104, 106, 1.25, 1.55, [0.55, 0.55, 0.95, 3], [0.62, 0.5, 0.72, -2], [0.66, 0.34, 0.5, -5]) },
  };
}

// ── packing ────────────────────────────────────────────────────────────

/** what goes into a file about where it comes from. the whole of it is in credits.txt. */
const by = (artist, terms) => ({ artist: `${artist}, changed`, copyright: `${terms}, see credits.txt` });

/**
 * the loops: how to make each, how loud it leaves here (lufs), how it is
 * packed (samples a second, lame's quality where 0 is best, and where it may
 * stop, in hz), how loud to begin playing it, and what it is for.
 *
 * the rates follow what is in the sound: slowed surf ends at 12 khz and
 * filtered crickets at 6, and more than twice that many samples buy nothing.
 * the quality is where a file, unpacked again and laid beside what went in,
 * still has every band at its level at every moment. the surf and the roar
 * get the most. the birds get the least: all it takes from them is the last
 * of the noise between two songs.
 */
const LOOPS = {
  shore: { make: shore, lufs: -24, rate: 32000, q: 6.5, top: 14000, gain: 1, by: by("Luftrum", "CC BY 4.0"), what: "Surf on the beach and the swell on the reef behind it, breathing. The title, the shore, and far under the ride." },
  roar: { make: roar, lufs: -20, rate: 24000, q: 4.8, gain: 1, by: by("Luftrum", "CC BY 4.0"), what: "The body of a big wave breaking, close. Level all the way through: its loudness and its filter belong to the wave." },
  hiss: { make: hiss, lufs: -26, rate: 32000, q: 7, gain: 0.6, by: by("Luftrum and gluckose", "CC BY 4.0"), what: "Foam, only the top of it. Under the board, in white water, and close on both sides in the barrel." },
  day: { make: day, lufs: -30, rate: 24000, q: 9, top: 9500, gain: 0.8, by: by("kvgarlic", "CC0"), what: "Birds in a green valley, some way off. By day, near land." },
  night: { make: night, lufs: -30, rate: 16000, q: 7, gain: 0.7, by: by("Lisa Redfern", "public domain"), what: "Three crickets on B, F sharp and D. By night, near land." },
  wind: { make: wind, lufs: -26, rate: 16000, q: 7, gain: 0.6, by: by("felix.blume", "CC0"), what: "Wind past the ears, level. Its loudness and its filter belong to the speed." },
  brook: { make: brook, lufs: -28, rate: 24000, q: 7, mono: true, gain: 0.7, by: by("gluckose", "CC0"), what: "Fresh water over stones. Mono: it stands in one place, so send it through a panner." },
};
/** the short sounds are packed together, at one peak, so none of them is packed worse for being quiet. */
const CALLS = { peak: -6, rate: 32000, q: 5.5, by: by("various", "CC BY 4.0 and CC0") };

/** no file may come nearer to full scale than this, unpacked. */
const PEAK = -3;
/** and all of them together weigh less than this. */
const BYTES = 1_900_000;
/**
 * how far a loop is carried on past both its ends. an mp3 begins with a
 * little silence, at most 0.105 s at the rates used here, that some browsers
 * cut away and some keep. kept, it moves everything. so the window begins
 * further in than that, and what it falls on follows itself either way.
 */
const LEAD = 0.15;
const EARLIEST = 0.12, LATEST = 0.2;
/** silence before each short sound and after it. the first is there for the smear an mp3 has before a bang. */
const BEFORE = 0.02, AFTER = 0.14;
/** how much longer than itself a short sound should be let play, for a browser that keeps that silence. */
const LATE = 0.08;

const need = (ok, words) => {
  if (!ok) throw new Error(words);
};

function pack(name, file, up, { rate, q, top, mono, by }) {
  const out = join(work, `${name}.v1.mp3`);
  ffmpeg(
    "-i", file,
    "-af", `volume=${up.toFixed(2)}dB,aresample=${rate}:resampler=soxr:precision=28`, "-ac", mono ? "1" : "2",
    "-c:a", "libmp3lame", "-q:a", String(q), ...(top ? ["-cutoff", String(top)] : []), "-joint_stereo", "1",
    "-map_metadata", "-1", "-metadata", `title=dyning: ${name}`, "-metadata", `artist=${by.artist}`, "-metadata", `copyright=${by.copyright}`,
    "-id3v2_version", "3", "-write_id3v1", "0", "-fflags", "+bitexact", "-flags:a", "+bitexact", out,
  );
  return out;
}

function packLoop(name, loop, spec) {
  const whole = n(loop.seconds), lead = n(LEAD);
  const rolled = render(`${name}-rolled`, [loop.file], [
    `[0:a]aloop=loop=2:size=${whole},atrim=start_sample=${whole - lead}:end_sample=${2 * whole + lead},asetpts=PTS-STARTPTS[out]`,
  ]);
  // the level is set by what comes out of the packed file. packing moves it by a tenth or two, so a second try is enough.
  let up = spec.lufs - measure(rolled).lufs;
  let out = "", got = null;
  for (let i = 0; i < 3 && !(got && Math.abs(got.lufs - spec.lufs) < 0.05); i++) {
    if (got) up += spec.lufs - got.lufs;
    out = pack(name, rolled, up, spec);
    got = measure(out);
  }
  const seconds = loop.seconds + 2 * LEAD;
  const channels = spec.mono ? 1 : 2;
  const heard = unpack(out, channels, spec.rate);
  need(heard.length === n(seconds, spec.rate) * channels, `${name} is not as long as it should be`);
  need(got.peak < PEAK, `${name} peaks at ${got.peak} dbtp`);
  // packing adds a noise of its own, and that does not repeat, so the two ends of the window miss each other by a hair.
  // many places will do for a beginning: take the one where they miss least.
  const period = n(loop.seconds, spec.rate);
  let from = 0, miss = Infinity;
  for (let i = n(EARLIEST, spec.rate); i < n(LATEST, spec.rate); i++) {
    let gap = 0;
    for (let k = (i - 1) * channels; k < (i + 1) * channels; k++) gap += (heard[k] - heard[k + period * channels]) ** 2;
    if (gap < miss) [from, miss] = [i, gap];
  }
  return { out, seconds, ...got, loopStart: from / spec.rate, loopEnd: (from + period) / spec.rate };
}

function packCalls() {
  const list = Object.entries(shots()).map(([name, { ear, files, graph }]) => {
    const made = render(`${name}-made`, files, graph);
    const file = render(name, [made], [`[0:a]volume=${(CALLS.peak - measure(made).sample).toFixed(2)}dB,aformat=channel_layouts=mono[out]`]);
    return { name, ear, file, seconds: unpack(file, 1, RATE).length / RATE };
  });
  // every place is a whole number of hundredths, so the table can say exactly where.
  let at = 0;
  for (const s of list) {
    s.start = at + BEFORE;
    s.room = Math.ceil((BEFORE + s.seconds + AFTER) * 100) / 100;
    at = Number((at + s.room).toFixed(2));
  }
  const strip = render("calls", list.map((s) => s.file), [
    ...list.map((s, i) => `[${i}:a]adelay=delays=${n(BEFORE)}S:all=1,apad=whole_len=${n(s.room)},atrim=end_sample=${n(s.room)}[s${i}]`),
    `${list.map((_, i) => `[s${i}]`).join("")}concat=n=${list.length}:v=0:a=1[out]`,
  ]);
  const out = pack("calls", strip, 0, { ...CALLS, mono: true });
  const got = measure(out);
  const heard = unpack(out, 1, CALLS.rate);
  need(heard.length === n(at, CALLS.rate), "calls is not as long as it should be");
  need(got.peak < PEAK, `calls peaks at ${got.peak} dbtp`);
  const top = (a, b) => heard.subarray(n(a, CALLS.rate), n(b, CALLS.rate)).reduce((m, v) => Math.max(m, Math.abs(v)), 1e-9);
  // ffmpeg cannot jump to an exact place in an mp3, so the strip is unpacked before it is cut.
  const flat = render("calls-unpacked", [out], ["[0:a]anull[out]"]);
  for (const s of list) {
    const loud = top(s.start, s.start + s.seconds);
    need(top(s.start - BEFORE, s.start - 0.005) < loud / 30, `something is heard before ${s.name}`);
    need(top(s.start + s.seconds + 0.04, s.start - BEFORE + s.room) < loud / 100, `${s.name} does not end`);
    const alone = render(`${s.name}-alone`, [[flat, s.start, s.start + s.seconds]], ["[0:a]anull[out]"]);
    s.gain = 10 ** ((s.ear - measure(alone, 0.5).loudest) / 20);
  }
  return { out, seconds: at, list, ...got };
}

// ── the table the game reads ───────────────────────────────────────────

const num = (v, digits = 3) => String(Number(v.toFixed(digits)));

function table(loops, calls) {
  const url = (name) => JSON.stringify(`/dyning/sound/${name}.v1.mp3`);
  const loopLines = Object.entries(loops).map(
    ([name, l]) => `  /** ${LOOPS[name].what} */\n  ${name}: { url: ${url(name)}, seconds: ${num(l.seconds)}, loopStart: ${num(l.loopStart, 6)}, loopEnd: ${num(l.loopEnd, 6)}, gain: ${LOOPS[name].gain} },`,
  );
  const shotLines = calls.list.map((s) => `    ${JSON.stringify(s.name)}: { start: ${num(s.start)}, seconds: ${num(s.seconds)}, gain: ${num(s.gain, 2)} },`);
  return `/**
 * The recorded sounds of Dyning: which files there are, and where in them to
 * play.
 *
 * Written by scripts/dyning/sound.mjs together with the files, so what it
 * says is true of them. Change the script, not this. Who recorded what is in
 * public/dyning/sound/credits.txt.
 *
 * The gains are a place to begin. With them the set is in balance with
 * itself: the roar on top, the surf four decibels under it, a drop of water
 * and a far gull barely there.
 */

export type LoopName = ${Object.keys(loops).map((k) => JSON.stringify(k)).join(" | ")};

/**
 * A sound with no beginning or end. It repeats every \`loopEnd - loopStart\`
 * seconds and the file runs on a little past both, so the window is seamless
 * by itself, whether or not the browser cuts away the silence an MP3 begins
 * with. It may be entered anywhere inside the window.
 */
export type Loop = {
  readonly url: string;
  /** The whole file, s. */
  readonly seconds: number;
  /** The window to repeat, s: an AudioBufferSourceNode's loopStart and loopEnd. */
  readonly loopStart: number;
  readonly loopEnd: number;
  /** How loud to play it at its fullest. */
  readonly gain: number;
};

export const LOOPS: Readonly<Record<LoopName, Loop>> = {
${loopLines.join("\n")}
};

export type ShotName =
${calls.list.map((s) => `  | ${JSON.stringify(s.name)}`).join("\n")};

/**
 * One short sound in the strip. Before \`start\` there are ${BEFORE} s of silence, and
 * after the sound at least ${AFTER} s. Let it play ${LATE} s longer than \`seconds\`: a
 * browser that keeps the silence an MP3 begins with is that much late, and
 * would cut the end off.
 */
export type Shot = {
  readonly start: number;
  readonly seconds: number;
  /** How loud to play it beside the loops, through a panner. Straight to both speakers a mono sound is 3 dB louder. */
  readonly gain: number;
};

/** Every short sound, in one mono file. Splashes go from a drop to the lip coming down. */
export const CALLS: { readonly url: string; readonly seconds: number; readonly shots: Readonly<Record<ShotName, Shot>> } = {
  url: ${url("calls")},
  seconds: ${num(calls.seconds)},
  shots: {
${shotLines.join("\n")}
  },
};
`;
}

// ── all of it ──────────────────────────────────────────────────────────

/** what the recipes above are cut from. */
let sea = "", water = "", birds = "";

function make() {
  for (const k of ["waves", "birds", "wind", "summer-night", "stream"]) {
    const file = join(rawDir, `${k}.ogg`);
    need(existsSync(file), `there is no ${file}`);
    render(k, [file], ["[0:a]anull[out]"]);
  }
  sea = cleanSea();
  water = cleanStream();
  birds = cleanBirds();

  const loops = Object.fromEntries(Object.entries(LOOPS).filter(([name]) => wanted(name)).map(([name, spec]) => [name, packLoop(name, spec.make(), spec)]));
  const calls = wanted("calls") ? packCalls() : null;
  const files = { ...loops, ...(calls && { calls }) };
  const bytes = Object.values(files).reduce((sum, f) => sum + statSync(f.out).size, 0);
  need(bytes < BYTES, `${bytes} bytes is too much`);

  // nothing is put in place until everything has come out right.
  const place = outDir ?? SHIP;
  mkdirSync(place, { recursive: true });
  for (const f of Object.values(files)) copyFileSync(f.out, join(place, basename(f.out)));
  if (!only) writeFileSync(outDir ? join(outDir, "recordings.ts") : TABLE, table(loops, calls));

  const line = (name, ...cells) => console.log(name.padEnd(9) + cells.map((c) => c.padStart(9)).join(""));
  line("name", "seconds", "kB", "LUFS", "LRA", "dBTP", "from", "to");
  for (const [name, f] of Object.entries(files)) {
    const window = f.loopEnd ? [num(f.loopStart, 4), num(f.loopEnd, 4)] : [];
    line(name, f.seconds.toFixed(2), (statSync(f.out).size / 1000).toFixed(1), f.lufs.toFixed(1), f.range.toFixed(1), f.peak.toFixed(1), ...window);
  }
  for (const s of calls?.list ?? []) console.log(`  ${s.name.padEnd(10)} at ${s.start.toFixed(2).padStart(5)} for ${s.seconds.toFixed(2)} s, gain ${s.gain.toFixed(2)}`);
  console.log(`${(bytes / 1000).toFixed(0)} kB in ${place}`);
}

try {
  make();
} finally {
  if (!keep) rmSync(work, { recursive: true, force: true });
}

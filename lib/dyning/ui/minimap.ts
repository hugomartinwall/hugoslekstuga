/**
 * The small map in the corner: a round one, to be held in the hand. The way
 * he looks is up, the sea turns under him, and the swell on it is the swell
 * that is out there at this moment: every line is a crest, white where it
 * breaks.
 *
 *   const mini = createMiniMap(button, calm);
 *   mini.sea(world);          once the sea is unpacked (until then it is a dish of plain water)
 *   mini.know(places, floats) what has been seen and found
 *   mini.mark(list)           other things that have a place: his home, the shop, flags
 *   mini.town(town)           the houses from above, once somebody has laid them out (town.ts)
 *   mini.frame(state, frame)  once a drawn frame; it draws itself every other one at the most
 *   mini.destroy();
 *
 * Two canvases. The lower one is the big chart's printing (map.ts) done
 * afresh each time for the little round of water it needs, by the graphics
 * card: some hundred thousand points, which is a hundredth of what the sea
 * behind it costs. The upper one has the ink that must stand upright: the
 * names, the marks, N, and the arrow.
 */
import { BREAKS } from "../content/breaks";
import { FLOATS } from "../content/floats";
import { PLACES } from "../content/places";
import { readPlane, type World } from "../sea/field";
import type { Frame, HudState } from "../types";
import { keep, type Kept } from "./again";
import { NOISE, SMOOTHLY, TINTS, build, soften } from "./map";
import type { Town } from "./town";

export type MarkKind = "home" | "shop" | "flag" | "bell" | "board";
export type Mark = { kind: MarkKind; x: number; z: number; name?: string };

export type MiniMap = {
  sea(world: World): void;
  know(places: readonly string[], floats: readonly number[]): void;
  mark(list: readonly Mark[]): void;
  town(t: Town | null): void;
  frame(s: HudState, f: Frame): void;
  destroy(): void;
};

/** What a life on land adds to it. The words of today's game do without. */
type Later = {
  mode?: "surf" | "foot";
  board?: { x: number; z: number } | null;
  route?: { next: readonly [number, number, number] | null } | null;
  coins?: readonly (readonly [number, number, number])[] | null;
};

export const MINI = {
  /** From him to the rim ahead, m: standing still, and as fast as he gets. */
  near: 260,
  far: 420,
  fast: 15,
  /** The same on his feet, among houses. */
  nearFoot: 88,
  farFoot: 150,
  fastFoot: 8,
  /** He stands this far below the middle, as a share of the map's radius: what is ahead is what one wants to see. */
  below: 0.24,
  /** The least time between two drawings, ms. */
  every: 30,
  /** In steps, for those who want nothing that swings: this many to the round. */
  steps: 16,
} as const;

/** How far it is to the rim, m, at a speed, m/s. */
export function rangeAt(speed: number, foot: boolean): number {
  const k = Math.max(0, Math.min(1, speed / (foot ? MINI.fastFoot : MINI.fast)));
  const e = k * k * (3 - 2 * k);
  return foot ? MINI.nearFoot + (MINI.farFoot - MINI.nearFoot) * e : MINI.near + (MINI.far - MINI.near) * e;
}

/** The shorter way round from one heading to another. */
export const turnTo = (from: number, to: number): number => {
  const d = (to - from) % (Math.PI * 2);
  return d > Math.PI ? d - Math.PI * 2 : d < -Math.PI ? d + Math.PI * 2 : d;
};

/** A heading in steps, that does not tremble on the edge between two of them. */
export function stepped(at: number, to: number, steps: number = MINI.steps): number {
  const one = (Math.PI * 2) / steps;
  return Math.abs(turnTo(at, to)) > one * 0.62 ? Math.round(to / one) * one : at;
}

/** The numbers of the dish, CSS px: its edge, the ring round the map, the map itself, and where in it he is. */
export type Dish = { size: number; edge: number; ring: number; map: number; mid: number };
export function dishOf(size: number): Dish {
  const edge = size / 2 - 1;
  const ring = size >= 130 ? 12 : 8.5;
  const map = edge - ring;
  return { size, edge, ring, map, mid: map * MINI.below };
}

/** Where a place in the world is on the glass, px from the middle of the dish, right and down. */
export function toGlass(d: Dish, scale: number, turn: number, dx: number, dz: number): [number, number] {
  const c = Math.cos(turn);
  const s = Math.sin(turn);
  return [(dx * c + dz * s) * scale, (dz * c - dx * s) * scale + d.mid];
}

/** Where the line from him to something far off crosses a circle of radius `r` round the middle. */
export function onRim(d: Dish, r: number, x: number, y: number): [number, number] {
  const dx = x;
  const dy = y - d.mid;
  const len = Math.hypot(dx, dy) || 1;
  const ux = dx / len;
  const uy = dy / len;
  const b = uy * d.mid;
  const t = -b + Math.sqrt(Math.max(0, b * b - d.mid * d.mid + r * r));
  return [ux * t, uy * t + d.mid];
}

/**
 * His board when it lies at his heels: under his own mark nobody would see it, and that is where it is when he has whistled.
 * So it is drawn at the end of that mark, the way it lies. Only the one he stands on is where he is.
 */
export function atHeels(d: Dish, x: number, y: number): [number, number] {
  const least = d.size < 130 ? 13 : 17;
  const len = Math.hypot(x, y - d.mid);
  return len < 0.01 || len >= least ? [x, y] : [(x / len) * least, ((y - d.mid) / len) * least + d.mid];
}

const LOOK = `#version 300 es
precision highp float;precision highp int;precision highp sampler2D;
uniform sampler2D uGround,uSoft,uT,uH,uB,uF;
uniform vec2 uPos;     // where he is, m
uniform vec2 uTurn;    // cosine and sine of the way he looks
uniform vec4 uDish;    // device px: half the canvas, the edge, the map, how far under the middle he is
uniform vec4 uScale;   // metres a device px; device px a CSS px; how light it is; one when it is small
uniform vec4 uTime;    // since the last whole wave, s; how many waves that was; which of them is meant; how much it glows
uniform float uSize,uPeriod,uSlow;
out vec4 o;
${NOISE}${SMOOTHLY}${TINTS}
float near_(float x){return x-round(x);}
float four(sampler2D t,vec2 q){
  ivec2 lim=ivec2(textureSize(t,0)-1);vec2 u=(q/uSize+.5)*vec2(lim+1)-.5,f=fract(u);ivec2 i=ivec2(floor(u));
  float a=texelFetch(t,clamp(i,ivec2(0),lim),0).r,b=texelFetch(t,clamp(i+ivec2(1,0),ivec2(0),lim),0).r;
  float c=texelFetch(t,clamp(i+ivec2(0,1),ivec2(0),lim),0).r,d=texelFetch(t,clamp(i+ivec2(1,1),ivec2(0),lim),0).r;
  return mix(mix(a,b,f.x),mix(c,d,f.x),f.y);
}
// How each wave of the train compares to the full one: setSize in sea/sea.ts, from nothing to one.
float setOf(float k){return clamp((.8+.2*(.5+.5*cos(.8975979*k))+.045*sin(k*2.399)+.03*sin(k*1.113+.6)-.74)/.32,0.,1.);}
void main(){
  vec2 c=vec2(gl_FragCoord.x-uDish.x,uDish.x-gl_FragCoord.y);
  float d=length(c),dpx=uScale.y;
  if(d>uDish.y+1.){o=vec4(0);return;}
  vec2 on=c-vec2(0.,uDish.w);
  vec2 p=uPos+uScale.x*vec2(uTurn.x*on.x-uTurn.y*on.y,uTurn.y*on.x+uTurn.x*on.y);
  vec3 col=vec3(0);

  if(d<uDish.z+1.){
    float m=uScale.x;
    vec2 q=clamp(p,-uSize*.5+6.,uSize*.5-6.),over=p-q;
    float out1=length(over);
    vec3 g=smoothly(uGround,p);
    float h=g.x,slope=length(g.yz);
    float shore=h/max(slope,.004)/m;
    float land=smoothstep(-.7,.7,shore);
    // ---- the bottom, in the chart's own steps
    float dep=mix(max(0.,-h),58.,smoothstep(0.,260.,out1));
    const float at[5]=float[5](2.,5.,10.,20.,40.);
    const float mid[6]=float[6](.9,3.4,7.4,15.,28.,52.);
    float band=0.,line=0.;
    for(int k=0;k<5;k++){
      float e=(dep-at[k])/max(slope,.0016)/m;
      band+=smoothstep(-.7,.7,e);
      line=max(line,(1.-smoothstep(.5*dpx-.5,.5*dpx+.5,abs(e)))*smoothstep(.004,.014,slope));
    }
    line*=1.-smoothstep(0.,90.,out1);
    int b=int(band);
    vec3 sea=water(mix(dep,mix(mid[min(b,5)],mid[min(b+1,5)],fract(band)),.55));
    sea=mix(sea,dep<6.?sea*vec3(.56,.77,.79):sea+vec3(.07,.10,.095),line*.5);
    // Coral: little crosses, that lie on the bottom and turn with it.
    vec2 w=mat2(.94,-.342,.342,.94)*p/19.,id=floor(w);
    vec2 r=mat2(.8,-.6,.6,.8)*(w-id-.5-.34*(vec2(hash(id),hash(id+7.7))-.5))*19./m/dpx;
    float cross_=min(max(abs(r.x)-1.7,abs(r.y)-.42),max(abs(r.y)-1.7,abs(r.x)-.42));
    float reef=smoothstep(4.2,2.6,dep)*smoothstep(.35,1.1,dep)*smoothstep(.1,.24,slope+.12*noise(p*.03))*step(.2,hash(id+3.1));
    sea=mix(sea,vec3(.03,.33,.37),(1.-smoothstep(-.35,.5,cross_))*reef*.55);
    sea=mix(sea,vec3(.94,.98,.92),smoothstep(-3.4*dpx,-.2*dpx,shore)*.5*smoothstep(-9.,-1.,h));
    // ---- over it
    vec3 soil=ground(h+7.*(noise(p*.021)-.5)*smoothstep(3.,20.,h));
    soil=mix(soil,vec3(.66,.63,.54),smoothstep(.75,1.7,slope)*.7*smoothstep(2.,14.,h));
    float wood=smoothstep(4.,14.,h)*smoothstep(260.,170.,h)*smoothstep(1.3,.7,slope);
    soil*=1.-wood*.26*(noise(p*.17)-.42);
    // The light comes over his left shoulder whichever way the map lies: it is a thing in a hand.
    vec2 n2=-g.yz*1.4;
    vec3 n=normalize(vec3(n2.x*uTurn.x+n2.y*uTurn.y,1.,n2.y*uTurn.x-n2.x*uTurn.y));
    float lit=dot(n,vec3(-.5519,.6409,-.5341))/.6409;
    vec3 shade=mix(vec3(.27,.41,.46),vec3(1.13,1.07,.95),smoothstep(-.25,1.75,lit)*1.12);
    shade*=.72+.56*clamp(.5+(h-texture(uSoft,clamp(p,-uSize*.5,uSize*.5)/uSize+.5).r)*.016,0.,1.);
    vec3 up=soil*shade;
    sea*=1.+clamp(lit-1.,-.5,.5)*.34;

    // ---- the swell, now
    float T=four(uT,q)-over.y*uSlow;
    float turn=(uTime.x-T)/uPeriod,ph=fract(turn);
    float who=floor(turn+.5);
    vec2 grad=vec2(near_(dFdx(ph)),near_(dFdy(ph)));
    float gr=max(length(grad),1e-5);
    vec2 uv=q/uSize+.5;
    float set=setOf(who+uTime.y),H=texture(uH,uv).r*(.86+.2*set),B=texture(uB,uv).r,F=texture(uF,uv).r;
    float wet=1.-smoothstep(0.,.6,land);
    float tall=smoothstep(.5,8.,H);
    float sparse=1.-smoothstep(.05,.13,gr*dpx);
    float e=abs(near_(ph))/gr;
    float wide=(mix(.5,.42,uScale.w)+mix(.95,.6,uScale.w)*tall*(.55+.45*set))*dpx;
    float crest=(1.-smoothstep(wide-.6,wide+.6,e))*sparse;
    // Dark in front of it, light behind: a wave seen from the air.
    sea*=1.-(.10+.16*tall)*smoothstep(.78,1.,ph)*sparse*wet;
    sea+=vec3(.55,.80,.74)*(.05+.15*tall)*exp(-ph*6.)*sparse*wet;
    float glow=uTime.w*(1.-smoothstep(.2,.8,abs(who-uTime.z)))*smoothstep(330.,90.,length(p-uPos));
    vec3 foam=mix(vec3(.96,1.,.96),vec3(1.,.80,.40),glow);
    sea=mix(sea,vec3(1.,.77,.36),glow*exp(-e/(5.5*dpx))*.55*wet*sparse);
    sea=mix(sea,foam,min(1.,crest*(.24+.62*tall*(.6+.4*set)+.6*glow))*wet);
    float broken=smoothstep(-.1,.6,B)*smoothstep(5.2,3.2,B)*smoothstep(.4,1.4,H);
    float lace=noise(p*.115)*.62+noise(p*.27)*.38;
    // Its front is an edge and wants to be a smooth one: a point just ahead of it is as much foam as it covers.
    float s=near_(ph)/gr;bool brink=abs(s)<1.;
    float from=brink?max(s,0.)*gr:ph;
    float body=max(broken*exp(-from*5.)*1.5,F*exp(-from*3.4)*.5)*(brink?smoothstep(-.8,.8,s):1.);
    float white=body*smoothstep(-.05,.85,lace+body*.5);
    sea=mix(sea,vec3(.985,1.,.97),clamp(white,0.,.96)*wet*step(.02,H));
    col=mix(sea,up,land)*uScale.z;

    // It lies a little way down in its ring: the ring's shade on it, deepest under the upper left, and the light that gets in under the lower right.
    vec2 u=c/max(d,1.);
    float rim=(uDish.z-d)/dpx,side=dot(u,vec2(-.707,-.707));
    col*=1.-.62*exp(-max(rim,0.)/(3.2+4.6*max(side,0.)))*(.62+.38*side);
    col+=vec3(.10,.15,.14)*uScale.z*exp(-max(rim,0.)/4.)*max(-side,0.)*.6;
    // The glass over it: one soft window, up on the left.
    vec2 k=c/uDish.z-vec2(-.30,-.46);
    col+=vec3(.9,1.,.97)*.10*smoothstep(1.02,.2,length(k*vec2(.92,1.5)))*smoothstep(.92,.55,d/uDish.z);
  }

  // ---- the ring: dark, turned, with the marks of the compass on it
  float ringed=smoothstep(uDish.z-.6,uDish.z+.6,d);
  vec2 u=c/max(d,1.);
  float side=dot(u,vec2(-.707,-.707)),k=(d-uDish.z)/max(uDish.y-uDish.z,1.);
  vec3 ring=mix(vec3(.018,.125,.155),vec3(.050,.235,.275),.5+.5*side*mix(-1.,1.,smoothstep(.05,.9,k)));
  ring+=vec3(.30,.42,.41)*.38*exp(-abs(k-.94)*9.)*max(side,0.);
  float ang=atan(c.x,-c.y)+atan(uTurn.y,uTurn.x);
  float mark=abs(near_(ang*3.8197186))/3.8197186*d;            // twenty-four to the round
  float third=abs(near_(ang*.9549297))/.9549297*d,north=abs(near_(ang*.1591549))*6.2831853*d;
  float tick=max((1.-smoothstep(.45*dpx-.5,.45*dpx+.5,mark))*.42*smoothstep(.34,.42,k)*smoothstep(.78,.70,k),
                 (1.-smoothstep(.62*dpx-.5,.62*dpx+.5,third))*.85*smoothstep(.22,.30,k)*smoothstep(.84,.76,k));
  ring=mix(ring,vec3(1.,.97,.92),tick*(1.-uScale.w*.35)*smoothstep(6.5*dpx,8.5*dpx,north)*mix(.72,1.,uScale.z));
  col=mix(col,ring*mix(.8,1.,uScale.z),ringed);
  // The hair of foam at its edge, and a thinner one where the map begins.
  float hair=1.-smoothstep(.55*dpx-.5,.55*dpx+.6,abs(d-uDish.y+.7*dpx));
  float thin=(1.-smoothstep(.3*dpx-.5,.3*dpx+.6,abs(d-uDish.z)))*(.34-.2*side);
  col=mix(col,vec3(1.,.973,.925)*mix(.82,1.,uScale.z),max(hair*.95,thin));
  float a=smoothstep(uDish.y+.5,uDish.y-.5,d);
  o=vec4(col*a,a);
}`;

type Drawn = { size(px: number): void; draw(d: Dish, dpr: number, at: Now): void; destroy(): void };
/** What the picture is of. */
type Now = { x: number; z: number; turn: number; range: number; time: number; meant: number; glow: number; light: number };

/** The water of it. Null where the graphics card has no more room for it: the dish is plain blue then, with its marks on. */
function createDish(canvas: HTMLCanvasElement, world: World): Drawn | null {
  const gl = canvas.getContext("webgl2", { alpha: true, antialias: false, depth: false, stencil: false, powerPreference: "low-power", preserveDrawingBuffer: false });
  if (!gl) return null;
  const program = build(gl, LOOK);
  const none = gl.createVertexArray();
  gl.bindVertexArray(none);
  gl.useProgram(program);
  const where = (name: string) => gl.getUniformLocation(program, name);
  const textures = ([["uGround", world.height, false], ["uSoft", soften(world.height), true], ["uT", world.T, false], ["uH", world.H, true], ["uB", world.B, true], ["uF", world.F, true]] as const).map(([name, p, blend], i) => {
    const t = gl.createTexture();
    gl.activeTexture(gl.TEXTURE0 + i);
    gl.bindTexture(gl.TEXTURE_2D, t);
    gl.texImage2D(gl.TEXTURE_2D, 0, blend ? gl.R16F : gl.R32F, p.n, p.n, 0, gl.RED, gl.FLOAT, p.data);
    const f = blend ? gl.LINEAR : gl.NEAREST;
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, f);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, f);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
    gl.uniform1i(where(name), i);
    return t;
  });
  const edge = world.size / 2 - 8;
  gl.uniform1f(where("uSize"), world.size);
  gl.uniform1f(where("uPeriod"), world.period);
  gl.uniform1f(where("uSlow"), (readPlane(world.T, world.size, -edge, 0) - readPlane(world.T, world.size, -edge, edge)) / edge);
  const u = { pos: where("uPos"), turn: where("uTurn"), dish: where("uDish"), scale: where("uScale"), time: where("uTime") };
  return {
    size(px) {
      canvas.width = canvas.height = px;
      gl.viewport(0, 0, px, px);
    },
    draw(d, dpr, at) {
      if (gl.isContextLost()) return;
      const waves = Math.floor(at.time / world.period);
      gl.uniform2f(u.pos, at.x, at.z);
      gl.uniform2f(u.turn, Math.cos(at.turn), Math.sin(at.turn));
      gl.uniform4f(u.dish, canvas.width / 2, d.edge * dpr, d.map * dpr, d.mid * dpr);
      gl.uniform4f(u.scale, at.range / ((d.map - -d.mid) * dpr), dpr, at.light, d.size < 130 ? 1 : 0);
      gl.uniform4f(u.time, at.time - waves * world.period, waves, at.meant - waves, at.glow);
      gl.drawArrays(gl.TRIANGLES, 0, 3);
    },
    destroy() {
      for (const t of textures) gl.deleteTexture(t);
      gl.deleteVertexArray(none);
      gl.deleteProgram(program);
      gl.getExtension("WEBGL_lose_context")?.loseContext();
    },
  };
}

/**
 * Is the way to it in the ring from however far off? Flags and bells are for those who are near; the way home, to the shop
 * and to the board one may want from anywhere. Seen from the sea home and the shop are one town, and home stands for it.
 */
export const fromAfar = (kind: MarkKind, foot: boolean): boolean => kind === "home" || kind === "board" || (kind === "shop" && foot);

const TAU = Math.PI * 2;
const FOAM = "#fff8ec";
const SUN = "#ffc65c";
const CORAL = "#ff6f4e";
const NIGHT = "rgba(5,44,54,.86)";

/** How light the map is, from the hour: at night a lit dish in the corner is all anybody would see. */
export function lightAt(day: number): number {
  const d = ((day % 1) + 1) % 1;
  const up = Math.min(1, Math.max(0, (d - 0.21) / 0.07));
  const down = Math.min(1, Math.max(0, (0.86 - d) / 0.1));
  return 0.56 + 0.44 * Math.min(up, down);
}

export function createMiniMap(button: HTMLElement, calm: () => boolean): MiniMap {
  const water = document.createElement("canvas");
  const ink = document.createElement("canvas");
  for (const [c, name] of [[water, "dy-mini-sea"], [ink, "dy-mini-ink"]] as const) {
    c.className = name;
    c.setAttribute("aria-hidden", "true");
  }
  button.prepend(water, ink);
  const pen = ink.getContext("2d");

  let world: World | null = null;
  let dish: Kept<Drawn> | null = null;
  let d = dishOf(168);
  let dpr = 1;
  let face = "sans-serif";
  let seen: readonly string[] = [];
  let found: readonly number[] = [];
  let marks: readonly Mark[] = [];
  let built: Town | null = null;

  let turn = 0;
  let range: number = MINI.near;
  let put = false;
  let x = 0;
  let z = 0;
  let drawn = 0;
  let glow = 0;
  let meant = 0;
  let sure = 0;
  let last: { s: HudState & Later; f: Frame } | null = null;

  const fit = (): void => {
    const size = button.clientWidth;
    if (size === 0) return;
    d = dishOf(size);
    dpr = Math.min(3, window.devicePixelRatio || 1);
    const px = Math.round(size * dpr);
    ink.width = ink.height = px;
    dish?.is?.size(px);
    face = getComputedStyle(button).fontFamily;
    if (last) picture(last.s, last.f);
  };
  const watch = new ResizeObserver(fit);
  watch.observe(button);

  // ---------------------------------------------------------------- the ink

  const halo = (g: CanvasRenderingContext2D, text: string, tx: number, ty: number, size: number, fill = FOAM, weight = 600): void => {
    g.font = `${weight} ${size}px ${face}`;
    g.lineWidth = size * 0.34;
    g.strokeStyle = "rgba(6,52,64,.72)";
    g.strokeText(text, tx, ty);
    g.fillStyle = fill;
    g.fillText(text, tx, ty);
  };
  const ringed = (g: CanvasRenderingContext2D, px: number, py: number, r: number, line: number, stroke: string, fill: string): void => {
    g.beginPath();
    g.arc(px, py, r, 0, TAU);
    g.fillStyle = fill;
    g.fill();
    g.lineWidth = line;
    g.strokeStyle = stroke;
    g.stroke();
  };
  /** The things that stand on the map or, when they are further off, in the ring at the way to them. `s`: how big. */
  const SHAPE: Readonly<Record<MarkKind, (g: CanvasRenderingContext2D, s: number) => void>> = {
    home(g, s) {
      g.beginPath();
      g.moveTo(0, -4.6 * s);
      g.lineTo(4.8 * s, -0.4 * s);
      g.lineTo(3.2 * s, -0.4 * s);
      g.lineTo(3.2 * s, 4 * s);
      g.lineTo(-3.2 * s, 4 * s);
      g.lineTo(-3.2 * s, -0.4 * s);
      g.lineTo(-4.8 * s, -0.4 * s);
      g.closePath();
    },
    shop(g, s) {
      // Two boards against a wall.
      g.beginPath();
      g.ellipse(-2 * s, 0, 1.7 * s, 4.9 * s, -0.16, 0, TAU);
      g.moveTo(4.2 * s, 0);
      g.ellipse(2.4 * s, 0.3 * s, 1.7 * s, 4.5 * s, 0.16, 0, TAU);
    },
    flag(g, s) {
      g.beginPath();
      g.moveTo(-2.4 * s, 5 * s);
      g.lineTo(-2.4 * s, -5 * s);
      g.lineTo(4.2 * s, -2.7 * s);
      g.lineTo(-1.1 * s, -0.3 * s);
      g.lineTo(-1.1 * s, 5 * s);
      g.closePath();
    },
    bell(g, s) {
      g.beginPath();
      g.moveTo(-4 * s, 2.8 * s);
      g.quadraticCurveTo(-2.7 * s, 1.4 * s, -2.6 * s, -1.4 * s);
      g.quadraticCurveTo(-2.4 * s, -4.4 * s, 0, -4.6 * s);
      g.quadraticCurveTo(2.4 * s, -4.4 * s, 2.6 * s, -1.4 * s);
      g.quadraticCurveTo(2.7 * s, 1.4 * s, 4 * s, 2.8 * s);
      g.closePath();
      g.moveTo(1.3 * s, 4.1 * s);
      g.arc(0, 4.1 * s, 1.3 * s, 0, TAU);
    },
    board(g, s) {
      g.beginPath();
      g.ellipse(0, 0, 2.1 * s, 6 * s, 0.5, 0, TAU);
    },
  };

  function paint(s: HudState & Later, f: Frame, light: number): void {
    if (!pen) return;
    const g = pen;
    const small = d.size < 130;
    const foot = s.mode === "foot";
    const scale = (d.map + d.mid) / range;
    const mid = ink.width / 2 / dpr;
    g.setTransform(dpr, 0, 0, dpr, 0, 0);
    g.clearRect(0, 0, d.size, d.size);
    g.translate(mid, mid);
    g.textAlign = "center";
    g.textBaseline = "alphabetic";
    g.lineJoin = "round";
    g.lineCap = "round";
    g.globalAlpha = 0.62 + 0.38 * light;

    // ---------- what lies on the map ----------
    g.save();
    g.beginPath();
    g.arc(0, 0, d.map - 0.5, 0, TAU);
    g.clip();
    const at = (px: number, pz: number): [number, number] => toGlass(d, scale, turn, px - x, pz - z);
    const inside = (q: readonly [number, number], room = 0): boolean => Math.hypot(q[0], q[1]) < d.map - room;
    if (built) {
      // The same turn and the same measure as `at`, with a metre for a unit.
      const c = Math.cos(turn) * scale;
      const e = Math.sin(turn) * scale;
      g.save();
      g.transform(c, -e, e, c, 0, d.mid);
      g.translate(-x, -z);
      g.imageSmoothingQuality = "medium";
      if (scale * dpr > 0.75) built.draw(g, x, z, range * 1.35);
      else built.far(g);
      g.restore();
    }
    for (const i of found) {
      const b = FLOATS[i];
      if (!b) continue;
      const q = at(b.x, b.z);
      if (!inside(q)) continue;
      const r = small ? 1.7 : 2.4;
      const ball = g.createRadialGradient(q[0] - r * 0.4, q[1] - r * 0.4, 0, q[0], q[1], r);
      ball.addColorStop(0, "#f2fff9");
      ball.addColorStop(0.45, "#8ff0d8");
      ball.addColorStop(1, "#1f9c8f");
      ringed(g, q[0], q[1], r, 0.8, "rgba(4,48,56,.7)", "#8ff0d8");
      g.fillStyle = ball;
      g.fill();
    }
    /** Room that a word has taken, so that no two stand on each other. */
    const taken: [number, number, number, number][] = [];
    const free = (px: number, py: number, w: number, h: number): boolean => !taken.some(([a, b, c, e]) => Math.abs(a - px) < (c + w) / 2 && Math.abs(b - py) < (e + h) / 2);
    const name = (text: string, q: readonly [number, number], size: number, off: number, weight: number, fill = FOAM): void => {
      g.font = `${weight} ${size}px ${face}`;
      const w = g.measureText(text).width;
      // Away from him, so that it is never under the arrow; and wholly on the glass.
      for (const way of q[1] < d.mid - 4 ? [-1, 1] : [1, -1]) {
        const ty = q[1] + way * (off + size * 0.36) + (way > 0 ? size * 0.36 : 0);
        const cy = ty - size * 0.34;
        const chord = Math.sqrt(Math.max(0, (d.map - 4) ** 2 - (Math.abs(cy) + size * 0.4) ** 2));
        if (chord < w / 2) continue;
        const tx = Math.max(-chord + w / 2, Math.min(chord - w / 2, q[0]));
        if (Math.abs(tx - q[0]) > w * 0.62 || !free(tx, cy, w + 4, size)) continue;
        if (Math.abs(tx) < w / 2 + 7 && Math.abs(cy - d.mid) < size * 0.5 + 9) continue;
        taken.push([tx, cy, w + 4, size]);
        halo(g, text, tx, ty, size, fill, weight);
        return;
      }
    };
    const waves = BREAKS.map((b) => ({ b, q: at(b.peak[0], b.peak[1]) }));
    for (const { b, q } of waves) {
      if (!inside(q, 3)) continue;
      ringed(g, q[0], q[1], small ? 2.5 : 3.3, small ? 1.3 : 1.6, FOAM, "rgba(6,60,72,.45)");
      taken.push([q[0], q[1], 8, 8]);
      name(b.name, q, small ? 10.5 : 12.5, small ? 5 : 6.5, 600);
    }
    const spots = PLACES.map((p) => ({ p, q: at(p.x, p.z), far: Math.hypot(p.x - x, p.z - z) })).filter(({ q }) => inside(q, 2)).sort((a, b) => a.far - b.far);
    let named = 0;
    for (const { p, q } of spots) {
      if (!seen.includes(p.id)) {
        if (free(q[0], q[1], 7, 9)) halo(g, "?", q[0], q[1] + 3.6, small ? 9 : 10.5, "rgba(255,248,236,.82)", 600);
        continue;
      }
      g.beginPath();
      g.arc(q[0], q[1], small ? 1.3 : 1.7, 0, TAU);
      g.lineWidth = 2;
      g.strokeStyle = "rgba(6,52,64,.6)";
      g.stroke();
      g.fillStyle = FOAM;
      g.fill();
      // One name at a time, of the nearest: the rest are on the big one.
      if (!small && named < 1 && Math.hypot(q[0], q[1] - d.mid) < d.map * 0.8) {
        name(p.name, q, 11, 4.5, 500);
        named++;
      }
    }
    for (const c of s.coins ?? []) {
      const q = at(c[0], c[2]);
      if (!inside(q)) continue;
      g.beginPath();
      g.arc(q[0], q[1], small ? 1 : 1.4, 0, TAU);
      g.fillStyle = SUN;
      g.fill();
    }
    g.restore();

    // ---------- on it, or in the ring at the way to it ----------
    const middle = d.map + d.ring * 0.5;
    const loose: Mark[] = [...marks];
    if (s.board) loose.push({ kind: "board", x: s.board.x, z: s.board.z });
    for (const m of loose) {
      let q = at(m.x, m.z);
      const here = inside(q, 5);
      if (!here && !fromAfar(m.kind, foot)) continue;
      if (!here) q = onRim(d, d.map - 5, q[0], q[1]);
      if (m.kind === "board") q = atHeels(d, q[0], q[1]);
      g.save();
      g.translate(q[0], q[1]);
      SHAPE[m.kind](g, small ? 0.78 : 0.98);
      g.lineWidth = 2.6;
      g.strokeStyle = NIGHT;
      g.stroke();
      g.fillStyle = m.kind === "board" ? SUN : FOAM;
      g.fill();
      g.restore();
    }
    let nearest = Infinity;
    for (const { q } of waves) nearest = Math.min(nearest, Math.hypot(q[0], q[1] - d.mid));
    for (const { q } of waves) {
      if (inside(q, 3)) continue;
      const r = onRim(d, middle, q[0], q[1]);
      const first = Math.hypot(q[0], q[1] - d.mid) === nearest;
      ringed(g, r[0], r[1], small ? 2.1 : first ? 3 : 2.6, small ? 1.1 : 1.4, FOAM, first ? FOAM : "rgba(6,60,72,1)");
    }
    const next = s.route?.next;
    if (next) {
      let q = at(next[0], next[2]);
      if (!inside(q, 6)) q = onRim(d, d.map - 5, q[0], q[1]);
      ringed(g, q[0], q[1], small ? 3.2 : 4.2, small ? 1.8 : 2.2, CORAL, "rgba(6,44,54,.5)");
    }
    // Where somebody waits for what he carries: full, and in the colour of whoever asked.
    const wish = s.errand;
    if (wish?.at) {
      let q = at(wish.at[0], wish.at[2]);
      if (!inside(q, 6)) q = onRim(d, d.map - 5, q[0], q[1]);
      ringed(g, q[0], q[1], small ? 5 : 6.2, small ? 1.2 : 1.4, "rgba(5,40,49,.62)", FOAM);
      ringed(g, q[0], q[1], small ? 3 : 3.9, 0.6, "rgba(5,40,49,.4)", wish.dye);
    }

    // ---------- north ----------
    {
      const [nx, ny] = [Math.sin(-turn) * middle, -Math.cos(-turn) * middle];
      const size = small ? 8.5 : 11;
      g.font = `700 ${size}px ${face}`;
      g.fillStyle = FOAM;
      g.fillText("N", nx, ny + size * 0.35);
    }

    // ---------- and he ----------
    const [fx, , fz] = f.rider.forward;
    // On his feet 0 looks south and it grows towards the east; here 0 is north, and clockwise.
    const nose = (foot && f.man ? Math.PI - f.man.yaw : Math.atan2(fx, -fz)) - turn;
    g.save();
    g.translate(0, d.mid);
    // What he can see of it: a little light, the way the picture looks.
    const sight = d.map * 0.62;
    const beam = g.createRadialGradient(0, 0, 4, 0, 0, sight);
    beam.addColorStop(0, "rgba(255,248,236,.34)");
    beam.addColorStop(1, "rgba(255,248,236,0)");
    g.beginPath();
    g.moveTo(0, 0);
    g.arc(0, 0, sight, -Math.PI / 2 - 0.5, -Math.PI / 2 + 0.5);
    g.closePath();
    g.fillStyle = beam;
    g.fill();
    g.rotate(nose);
    const a = small ? 0.62 : 0.82;
    g.scale(a, a);
    g.beginPath();
    g.moveTo(0, -13);
    g.bezierCurveTo(4.9, -7.2, 6.4, 1.6, 4.3, 10.4);
    g.lineTo(0, 7.6);
    g.lineTo(-4.3, 10.4);
    g.bezierCurveTo(-6.4, 1.6, -4.9, -7.2, 0, -13);
    g.closePath();
    g.lineWidth = 3.4;
    g.strokeStyle = "rgba(5,40,49,.9)";
    g.stroke();
    g.fillStyle = SUN;
    g.fill();
    g.restore();
    g.globalAlpha = 1;
  }

  function picture(s: HudState & Later, f: Frame): void {
    const light = lightAt(f.day);
    dish?.is?.draw(d, dpr, { x, z, turn, range, time: f.time, meant, glow, light });
    paint(s, f, light);
  }

  return {
    sea(w) {
      world = w;
      // Taken away and made again (again.ts), it is a dish of plain water in between, with everything on it that has a place.
      dish = keep(water, (c) => createDish(c, w), (is) => {
        button.toggleAttribute("data-plain", !is);
        if (is) fit();
      });
      button.toggleAttribute("data-plain", !dish.is);
      fit();
    },
    know(places, floats) {
      seen = places;
      found = floats;
    },
    mark(list) {
      marks = list;
    },
    town(t) {
      built = t;
    },
    frame(s, f) {
      const now = performance.now();
      if (now - drawn < MINI.every) return;
      const dt = Math.min(0.25, (now - drawn) / 1000);
      drawn = now;
      const later = s as HudState & Later;
      const { pos } = f.rider;
      const far = put ? Math.hypot(pos[0] - x, pos[2] - z) : 1e9;
      x = pos[0];
      z = pos[2];
      const [lx, , lz] = f.camera.forward;
      const looks = Math.hypot(lx, lz) > 0.05 ? Math.atan2(lx, -lz) : turn;
      const want = rangeAt(s.speed, later.mode === "foot");
      if (far > 60) {
        // Put down somewhere else: it was turned while nobody looked.
        turn = calm() ? stepped(looks + 9, looks) : looks;
        range = want;
        put = true;
      } else if (calm()) {
        turn = stepped(turn, looks);
        if (Math.abs(want - range) > 60) range = want;
      } else {
        turn += turnTo(turn, looks) * (1 - Math.exp(-14 * dt));
        range += (want - range) * (1 - Math.exp(-0.9 * dt));
      }
      // Which wave of the train is the one that is told about: the next whose crest has not been where he is.
      const next = s.incoming;
      if (world && next) {
        sure = next.seconds;
        meant = Math.round((f.time + sure - readPlane(world.T, world.size, x, z)) / world.period);
      }
      glow += ((next ? 1 : 0) - glow) * (1 - Math.exp(-(next ? 2.2 : 3.5) * dt));
      last = { s: later, f };
      picture(later, f);
    },
    destroy() {
      watch.disconnect();
      const sheet = dish?.canvas ?? water;
      dish?.destroy();
      sheet.remove();
      ink.remove();
    },
  };
}

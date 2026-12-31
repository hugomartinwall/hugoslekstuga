/**
 * The chart, as a picture: the island in relief, the bottom of the sea in
 * tints and fine lines, and the swell on its way in over it.
 *
 * It is drawn in two goes. The first is the printed part, once for each
 * size of page: ground, depths, contours, reefs, and for every point of
 * water when the next crest is there. The second is the living part, many
 * times a second and next to nothing to do: it lights the relief and moves
 * the crests. Nothing in it is made up: the crest lines are the same solved
 * arrival times that the game's own waves run on, so they slow down, bend
 * and break here where they do out there.
 *
 *   const island = createIsland(world);      null without WebGL 2
 *   island.size(w, h, dpr); island.look(view);
 *   island.draw(seconds, lightX, lightY);    light: -1..1, 0 0 is north-west
 *   island.destroy();
 */
import { readPlane, type Plane, type World } from "../sea/field";
import { keep } from "./again";

/** What is on the page: the place in its middle, m, and how many CSS px a metre is. */
export type ChartView = { x: number; z: number; scale: number };

export type Island = {
  readonly canvas: HTMLCanvasElement;
  readonly world: World;
  size(w: number, h: number, dpr: number): void;
  look(view: ChartView): void;
  draw(time: number, lightX: number, lightY: number): void;
  destroy(): void;
};

/** More device pixels than this are not worth what they cost. */
const MOST = 5_000_000;

export const PAGE = `#version 300 es
void main(){vec2 p=vec2(float((gl_VertexID<<1)&2),float(gl_VertexID&2));gl_Position=vec4(p*2.-1.,0.,1.);}`;

/** What the big chart and the small one (minimap.ts) are both printed with. */
export const NOISE = `float hash(vec2 p){vec3 q=fract(vec3(p.xyx)*.1031);q+=dot(q,q.yzx+33.33);return fract((q.x+q.y)*q.z);}
float noise(vec2 p){vec2 i=floor(p),f=fract(p);f*=f*(3.-2.*f);return mix(mix(hash(i),hash(i+vec2(1,0)),f.x),mix(hash(i+vec2(0,1)),hash(i+vec2(1,1)),f.x),f.y);}
`;
export const SMOOTHLY = `// A cubic B-spline over a plane, with its slope: 16 looks, and no facet anywhere.
vec3 smoothly(sampler2D t,vec2 p){
  int n=textureSize(t,0).x;vec2 u=(clamp(p,-uSize*.5+4.,uSize*.5-4.)/uSize+.5)*float(n)-.5;
  vec2 i=floor(u),f=u-i,g=1.-f;
  vec2 w[4]=vec2[4](g*g*g/6.,(4.-6.*f*f+3.*f*f*f)/6.,(4.-6.*g*g+3.*g*g*g)/6.,f*f*f/6.);
  vec2 d[4]=vec2[4](-g*g*.5,(3.*f*f-4.*f)*.5,(4.*g-3.*g*g)*.5,f*f*.5);
  vec3 s=vec3(0);
  for(int y=0;y<4;y++)for(int x=0;x<4;x++){
    float v=texelFetch(t,clamp(ivec2(i)+ivec2(x-1,y-1),ivec2(0),ivec2(n-1)),0).r;
    s+=v*vec3(w[x].x*w[y].y,d[x].x*w[y].y,w[x].x*d[y].y);
  }
  return s*vec3(1.,vec2(float(n)/uSize));
}
`;
export const TINTS = `vec3 water(float d){
  const vec3 c[7]=vec3[7](vec3(.72,.92,.82),vec3(.49,.83,.76),vec3(.27,.70,.68),vec3(.13,.56,.59),vec3(.075,.43,.49),vec3(.052,.335,.40),vec3(.038,.265,.325));
  const float at[7]=float[7](0.,2.,5.,10.,20.,34.,58.);
  vec3 o=c[0];for(int k=1;k<7;k++)o=mix(o,c[k],smoothstep(at[k-1],at[k],d));return o;
}
vec3 ground(float h){
  const vec3 c[7]=vec3[7](vec3(.955,.875,.69),vec3(.60,.70,.42),vec3(.29,.50,.32),vec3(.23,.44,.31),vec3(.40,.53,.36),vec3(.66,.66,.48),vec3(.87,.83,.70));
  const float at[7]=float[7](1.2,4.5,16.,90.,170.,250.,340.);
  vec3 o=c[0];for(int k=1;k<7;k++)o=mix(o,c[k],smoothstep(at[k-1],at[k],h));return o;
}
`;

const PRINT = `#version 300 es
precision highp float;precision highp int;precision highp sampler2D;
uniform sampler2D uGround,uSoft,uT,uH,uB,uF;
uniform vec4 uView;   // the middle of the page, m; metres a device px; device px a CSS px
uniform vec2 uPage;   // device px
uniform float uSize,uPeriod,uSlow; // s a metre, out where nothing holds a wave back
layout(location=0) out vec4 oInk;    // the colour as printed, and how much of it is land
layout(location=1) out vec4 oSwell;  // when the crest is here (16 bits), how high, how far it has broken
layout(location=2) out vec4 oForm;   // which way the ground looks, how it lies among its neighbours, how white the water gets
${NOISE}${SMOOTHLY}${TINTS}void main(){
  vec2 px=vec2(gl_FragCoord.x,uPage.y-gl_FragCoord.y);
  vec2 p=uView.xy+(px-uPage*.5)*uView.z;
  vec2 q=clamp(p,-uSize*.5+6.,uSize*.5-6.),over=p-q;
  float out1=length(over);
  vec3 g=smoothly(uGround,p);
  float h=g.x,slope=length(g.yz);
  // How many device px from the shore, the slope having the say.
  float shore=h/max(slope,.004)/uView.z;
  float land=smoothstep(-.6,.6,shore);
  float dpx=uView.w;

  // ---- under water
  float d=mix(max(0.,-h),58.,smoothstep(0.,260.,out1));
  const float at[6]=float[6](2.,5.,10.,20.,30.,50.);
  float band=0.,line=0.;
  for(int k=0;k<6;k++){
    float e=(d-at[k])/max(slope,.0016)/uView.z;
    band+=smoothstep(-.6,.6,e);
    float thick=(k==1||k==3)?.62:.46;
    line=max(line,(1.-smoothstep(thick*dpx-.5,thick*dpx+.5,abs(e)))*smoothstep(.0035,.012,slope)*((k==1||k==3)?1.:.72));
  }
  line*=1.-smoothstep(0.,90.,out1);
  const float mid[7]=float[7](.9,3.4,7.4,15.,25.,40.,58.);
  int b=int(band);float step_=mix(mid[min(b,6)],mid[min(b+1,6)],fract(band));
  vec3 sea=water(mix(d,step_,.62));
  sea=mix(sea,d<6.?sea*vec3(.52,.74,.76):sea+vec3(.085,.12,.115),line*.62);
  // Coral: the little crosses of a chart, where the bottom is close and it is not the beach.
  vec2 cell=mat2(.94,-.342,.342,.94)*px/dpx/7.5,id=floor(cell);
  vec2 c=(cell-id-.5-.34*(vec2(hash(id),hash(id+7.7))-.5))*7.5;
  vec2 r=mat2(.8,-.6,.6,.8)*c;
  float cross_=min(max(abs(r.x)-1.9,abs(r.y)-.42),max(abs(r.y)-1.9,abs(r.x)-.42));
  float reef=smoothstep(3.9,2.4,d)*smoothstep(.35,1.1,d)*smoothstep(.1,.26,slope+.12*noise(p*.03))*step(.24,hash(id+3.1));
  sea=mix(sea,vec3(.03,.33,.37),(1.-smoothstep(-.35,.45,cross_))*reef*.5);
  // The last of the water is light, and lies along the shore like something put there with a brush.
  sea=mix(sea,vec3(.94,.98,.92),smoothstep(-4.2*dpx,-.2*dpx,shore)*.5*smoothstep(-9.,-1.,h));

  // ---- over it
  vec3 soil=ground(h+7.*(noise(p*.021)-.5)*smoothstep(3.,20.,h));
  soil=mix(soil,vec3(.66,.63,.54),smoothstep(.75,1.7,slope)*.7*smoothstep(2.,14.,h));
  // Trees, as an engraver would have them: a grain that is only there where there is forest.
  float wood=smoothstep(4.,14.,h)*smoothstep(260.,170.,h)*smoothstep(1.3,.7,slope);
  soil*=1.-wood*.20*(noise(px/dpx*.62)-.42);

  float soft=smoothly(uSoft,p).x;
  vec3 n=normalize(vec3(-g.y*1.25,1.,-g.z*1.25));
  float dots=(hash(px)-.5)/255.;
  vec3 ink=mix(sea,soil,land);
  ink*=1.+(hash(px*.73+11.)-.5)*.022;
  oInk=vec4(ink+dots,land);

  // ---- the swell
  ivec2 lim=ivec2(textureSize(uT,0)-1);vec2 u=(q/uSize+.5)*vec2(lim+1)-.5,f=fract(u);ivec2 i=ivec2(floor(u));
  float t00=texelFetch(uT,clamp(i,ivec2(0),lim),0).r,t10=texelFetch(uT,clamp(i+ivec2(1,0),ivec2(0),lim),0).r;
  float t01=texelFetch(uT,clamp(i+ivec2(0,1),ivec2(0),lim),0).r,t11=texelFetch(uT,clamp(i+ivec2(1,1),ivec2(0),lim),0).r;
  float T=mix(mix(t00,t10,f.x),mix(t01,t11,f.x),f.y);
  // Past the edge of what was solved it is open sea: the front goes on, straight, at the speed it had.
  T-=over.y*uSlow;
  float ph=fract(T/uPeriod)*255.996;
  vec2 uv=q/uSize+.5;
  oSwell=vec4(floor(ph)/255.,fract(ph),clamp(texture(uH,uv).r/17.,0.,1.),clamp((texture(uB,uv).r+1.)/6.,0.,1.));
  oForm=vec4(n.xz*.5+.5+dots,clamp(.5+(h-soft)*.016,0.,1.),texture(uF,uv).r);
}`;

const LIVE = `#version 300 es
precision highp float;precision highp int;precision highp sampler2D;
uniform sampler2D uInk,uSwell,uForm;
uniform float uTime,uPeriod,uDpx;
uniform vec3 uLight;
out vec4 o;
${NOISE}float near_(float x){return x-round(x);}
void main(){
  ivec2 at=ivec2(gl_FragCoord.xy);
  vec4 ink=texelFetch(uInk,at,0),sw=texelFetch(uSwell,at,0),fo=texelFetch(uForm,at,0);
  float land=ink.a;
  // ---- light on the ground: warm from the north-west, and a blue-green shade
  vec2 nn=fo.xy*2.-1.;vec3 n=vec3(nn.x,sqrt(max(.02,1.-dot(nn,nn))),nn.y);
  float lit=dot(n,uLight)/uLight.y;
  vec3 shade=mix(vec3(.27,.41,.46),vec3(1.13,1.07,.95),smoothstep(-.25,1.75,lit)*1.12);
  shade*=.72+.56*fo.z;
  vec3 up=ink.rgb*shade;
  // The bottom has its relief too, seen through the water.
  vec3 sea=ink.rgb*(1.+clamp(lit-1.,-.5,.5)*.34);

  // ---- the crests: 0 where one is, growing behind it
  float ph=fract(uTime/uPeriod-(floor(sw.r*255.+.5)+sw.g)/255.996);
  float g=length(vec2(near_(dFdx(ph)),near_(dFdy(ph))));
  float H=sw.b*17.,B=sw.a*6.-1.;
  float wet=1.-smoothstep(0.,.6,land);
  float tall=smoothstep(.5,9.,H);
  // Where they come too close to tell apart (the back of a reef) they are left out.
  float sparse=1.-smoothstep(.045,.12,g*uDpx);
  float e=abs(near_(ph))/max(g,1e-5);
  float w=(.42+.75*tall)*uDpx;
  float line=(1.-smoothstep(w-.6,w+.6,e))*sparse;
  sea*=1.-(.07+.13*tall)*smoothstep(.80,1.,ph)*sparse*wet;
  sea+=vec3(.55,.80,.74)*(.05+.13*tall)*exp(-ph*6.)*sparse*wet;
  sea=mix(sea,vec3(.95,1.,.96),line*(.20+.55*tall)*wet);
  // White where it has broken, and lace behind that.
  float broken=smoothstep(-.1,.7,B)*smoothstep(5.2,3.2,B);
  float lace=noise(gl_FragCoord.xy/uDpx*vec2(.42,.2))*.62+noise(gl_FragCoord.xy/uDpx*.9)*.38;
  float body=max(broken*exp(-ph*5.5)*1.35,fo.a*exp(-ph*3.4)*.5);
  float white=body*smoothstep(-.05,.85,lace+body*.45);
  sea=mix(sea,vec3(.985,1.,.97),clamp(white,0.,.94)*wet*step(.02,H));
  o=vec4(mix(sea,up,land),1.);
}`;

export function build(gl: WebGL2RenderingContext, fragment: string): WebGLProgram {
  const p = gl.createProgram();
  for (const [type, text] of [
    [gl.VERTEX_SHADER, PAGE],
    [gl.FRAGMENT_SHADER, fragment],
  ] as const) {
    const s = gl.createShader(type);
    if (!p || !s) throw new Error("dyning: the chart could not be drawn");
    gl.shaderSource(s, text);
    gl.compileShader(s);
    gl.attachShader(p, s);
    if (!gl.getShaderParameter(s, gl.COMPILE_STATUS) && !gl.isContextLost()) throw new Error(`dyning: chart shader: ${gl.getShaderInfoLog(s)}`);
    gl.deleteShader(s);
  }
  gl.linkProgram(p);
  if (!gl.getProgramParameter(p, gl.LINK_STATUS) && !gl.isContextLost()) throw new Error(`dyning: chart: ${gl.getProgramInfoLog(p)}`);
  return p;
}

/** The ground with everything smaller than a hill taken away: 8 by 8 into one. */
export function soften(p: Plane): Plane {
  const by = 8;
  const n = p.n / by;
  const data = new Float32Array(n * n);
  for (let j = 0, i = 0; j < p.n; j++) {
    const row = ((j / by) | 0) * n;
    for (let x = 0; x < p.n; x++, i++) data[row + ((x / by) | 0)] += p.data[i] / (by * by);
  }
  return { n, data };
}

/** All of it that lies in the graphics card, for one canvas: the printing press, and the lamp over the printed sheet. */
type Press = { print(w: number, h: number, dpx: number, view: ChartView): void; light(w: number, h: number, dpx: number, time: number, lightX: number, lightY: number): void; destroy(): void };

function createPress(canvas: HTMLCanvasElement, world: World, soft: Plane): Press | null {
  // It is drawn without a hole anywhere, but must not say so here: a canvas that is known to be opaque is laid down without blending, and where the round shape the page opens in cuts it off there was black.
  const gl = canvas.getContext("webgl2", { alpha: true, antialias: false, depth: false, stencil: false, powerPreference: "low-power", preserveDrawingBuffer: false });
  if (!gl) return null;

  const print = build(gl, PRINT);
  const live = build(gl, LIVE);
  const none = gl.createVertexArray();
  gl.bindVertexArray(none);

  /** One plane of numbers. Whole floats where they are looked up one by one, halves where the card does the blending. */
  const planes = ([["uGround", world.height, false], ["uSoft", soft, false], ["uT", world.T, false], ["uH", world.H, true], ["uB", world.B, true], ["uF", world.F, true]] as const).map(([name, p, blend]) => {
    const t = gl.createTexture();
    gl.bindTexture(gl.TEXTURE_2D, t);
    gl.texImage2D(gl.TEXTURE_2D, 0, blend ? gl.R16F : gl.R32F, p.n, p.n, 0, gl.RED, gl.FLOAT, p.data);
    const f = blend ? gl.LINEAR : gl.NEAREST;
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, f);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, f);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
    return [name, t] as const;
  });

  const sheet = gl.createFramebuffer();
  const plates = [0, 1, 2].map(() => gl.createTexture());
  const where = (p: WebGLProgram, name: string) => gl.getUniformLocation(p, name);
  const u = {
    view: where(print, "uView"),
    page: where(print, "uPage"),
    time: where(live, "uTime"),
    dpx: where(live, "uDpx"),
    light: where(live, "uLight"),
  };
  gl.useProgram(print);
  planes.forEach(([name], i) => gl.uniform1i(where(print, name), i));
  gl.uniform1f(where(print, "uSize"), world.size);
  gl.uniform1f(where(print, "uPeriod"), world.period);
  const edge = world.size / 2 - 8;
  gl.uniform1f(where(print, "uSlow"), (readPlane(world.T, world.size, -edge, 0) - readPlane(world.T, world.size, -edge, edge)) / edge);
  gl.useProgram(live);
  ["uInk", "uSwell", "uForm"].forEach((name, i) => gl.uniform1i(where(live, name), i));
  gl.uniform1f(where(live, "uPeriod"), world.period);

  return {
    print(w, h, dpx, view) {
      gl.bindFramebuffer(gl.FRAMEBUFFER, sheet);
      plates.forEach((t, i) => {
        gl.activeTexture(gl.TEXTURE0);
        gl.bindTexture(gl.TEXTURE_2D, t);
        gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA8, w, h, 0, gl.RGBA, gl.UNSIGNED_BYTE, null);
        for (const k of [gl.TEXTURE_MIN_FILTER, gl.TEXTURE_MAG_FILTER]) gl.texParameteri(gl.TEXTURE_2D, k, gl.NEAREST);
        for (const k of [gl.TEXTURE_WRAP_S, gl.TEXTURE_WRAP_T]) gl.texParameteri(gl.TEXTURE_2D, k, gl.CLAMP_TO_EDGE);
        gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0 + i, gl.TEXTURE_2D, t, 0);
      });
      gl.drawBuffers([gl.COLOR_ATTACHMENT0, gl.COLOR_ATTACHMENT1, gl.COLOR_ATTACHMENT2]);
      gl.viewport(0, 0, w, h);
      gl.useProgram(print);
      planes.forEach(([, t], i) => {
        gl.activeTexture(gl.TEXTURE0 + i);
        gl.bindTexture(gl.TEXTURE_2D, t);
      });
      gl.uniform4f(u.view, view.x, view.z, 1 / (view.scale * dpx), dpx);
      gl.uniform2f(u.page, w, h);
      gl.drawArrays(gl.TRIANGLES, 0, 3);
      gl.bindFramebuffer(gl.FRAMEBUFFER, null);
    },
    light(w, h, dpx, time, lightX, lightY) {
      gl.viewport(0, 0, w, h);
      gl.useProgram(live);
      plates.forEach((t, i) => {
        gl.activeTexture(gl.TEXTURE0 + i);
        gl.bindTexture(gl.TEXTURE_2D, t);
      });
      const lx = -0.62 + 0.42 * lightX;
      const lz = -0.6 + 0.42 * lightY;
      const len = Math.hypot(lx, 0.72, lz);
      gl.uniform3f(u.light, lx / len, 0.72 / len, lz / len);
      gl.uniform1f(u.time, time % world.period);
      gl.uniform1f(u.dpx, dpx);
      gl.drawArrays(gl.TRIANGLES, 0, 3);
    },
    destroy() {
      for (const [, t] of planes) gl.deleteTexture(t);
      for (const t of plates) gl.deleteTexture(t);
      gl.deleteFramebuffer(sheet);
      gl.deleteVertexArray(none);
      gl.deleteProgram(print);
      gl.deleteProgram(live);
      gl.getExtension("WEBGL_lose_context")?.loseContext();
    },
  };
}

export function createIsland(world: World): Island | null {
  let w = 0;
  let h = 0;
  let dpx = 1;
  let view: ChartView = { x: 0, z: 0, scale: 0.3 };
  let printed = false;
  /** The last moment that was asked for: a picture that comes back while nothing moves has to know which. */
  let last: [number, number, number] | null = null;

  const soft = soften(world.height);
  const first = document.createElement("canvas");
  first.setAttribute("aria-hidden", "true");
  const kept = keep(first, (c) => createPress(c, world, soft), (is) => {
    printed = false;
    if (is && last) draw(...last);
  });
  if (!kept.is) {
    kept.destroy();
    return null;
  }

  function draw(time: number, lightX: number, lightY: number): void {
    last = [time, lightX, lightY];
    const press = kept.is;
    if (!press || w === 0) return;
    if (!printed) {
      printed = true;
      press.print(w, h, dpx, view);
    }
    press.light(w, h, dpx, time, lightX, lightY);
  }

  return {
    get canvas() {
      return kept.canvas;
    },
    world,
    size(cw, ch, ratio) {
      const k = Math.min(Math.max(1, Math.min(ratio, 3)), Math.sqrt(MOST / Math.max(1, cw * ch)));
      const nw = Math.max(1, Math.round(cw * k));
      const nh = Math.max(1, Math.round(ch * k));
      if (nw === w && nh === h) return;
      w = kept.canvas.width = nw;
      h = kept.canvas.height = nh;
      dpx = nw / Math.max(1, cw);
      printed = false;
    },
    look(v) {
      if (v.x === view.x && v.z === view.z && v.scale === view.scale) return;
      view = v;
      printed = false;
    },
    draw,
    destroy() {
      const { canvas } = kept;
      kept.destroy();
      canvas.remove();
    },
  };
}

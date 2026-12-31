/**
 * One triangle over the whole of a target: how the small textures the
 * water is made of are drawn. Leaves the renderer as it found it.
 */
import * as THREE from "three";

const tri = /* @__PURE__ */ (() => {
  let g: THREE.BufferGeometry | null = null;
  return () => {
    if (!g) {
      g = new THREE.BufferGeometry();
      g.setAttribute("position", new THREE.BufferAttribute(new Float32Array([-1, -1, 0, 3, -1, 0, -1, 3, 0]), 3));
    }
    return g;
  };
})();

const VERT = /* glsl */ `
in vec3 position;
out vec2 vUv;
void main() { vUv = position.xy * 0.5 + 0.5; gl_Position = vec4(position.xy, 0.0, 1.0); }
`;

export class Pass {
  readonly material: THREE.RawShaderMaterial;
  private readonly scene = new THREE.Scene();
  private readonly camera = new THREE.Camera();
  constructor(frag: string, uniforms: Record<string, THREE.IUniform>, defines: Record<string, string | number> = {}) {
    this.material = new THREE.RawShaderMaterial({
      glslVersion: THREE.GLSL3,
      vertexShader: VERT,
      fragmentShader: `precision highp float;\nprecision highp int;\nprecision highp sampler2D;\nin vec2 vUv;\nout vec4 outColor;\n${frag}`,
      uniforms,
      defines,
      depthTest: false,
      depthWrite: false,
      blending: THREE.NoBlending,
    });
    const m = new THREE.Mesh(tri(), this.material);
    m.frustumCulled = false;
    this.scene.add(m);
    this.scene.matrixWorldAutoUpdate = false;
  }
  run(renderer: THREE.WebGLRenderer, target: THREE.WebGLRenderTarget | null): void {
    const was = renderer.getRenderTarget();
    const clear = renderer.autoClear;
    const shadow = renderer.shadowMap.autoUpdate;
    renderer.autoClear = false;
    renderer.shadowMap.autoUpdate = false;
    renderer.setRenderTarget(target);
    renderer.render(this.scene, this.camera);
    renderer.setRenderTarget(was);
    renderer.autoClear = clear;
    renderer.shadowMap.autoUpdate = shadow;
  }
  dispose(): void {
    this.material.dispose();
  }
}

/** Can this machine draw into half floats? Nearly all can; the ones that cannot get bytes. */
export function floatTarget(renderer: THREE.WebGLRenderer): THREE.TextureDataType {
  const gl = renderer.getContext();
  return gl.getExtension("EXT_color_buffer_float") || gl.getExtension("EXT_color_buffer_half_float") ? THREE.HalfFloatType : THREE.UnsignedByteType;
}

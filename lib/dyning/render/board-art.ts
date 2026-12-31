/**
 * What is painted on the deck: a low sun over a few lines of swell, in the
 * colours of the island. The nose is up, as the rider sees it.
 */

const CREAM = "#fff3df";
const INK = "#0c4a55";

function swell(c: CanvasRenderingContext2D, w: number, y: number, lift: number, phase: number, waves: number): void {
  c.beginPath();
  c.moveTo(-4, y + 2000);
  for (let i = 0; i <= 60; i++) {
    const u = i / 60;
    const a = (u * waves + phase) * Math.PI * 2;
    // Crests are sharper than troughs.
    const s = Math.sin(a) + 0.26 * Math.sin(a * 2 + 0.9);
    c.lineTo(-4 + u * (w + 8), y - s * lift);
  }
  c.lineTo(w + 4, y + 2000);
  c.closePath();
  c.fill();
}

export function paintBoard(make: () => HTMLCanvasElement = () => document.createElement("canvas")): HTMLCanvasElement {
  const canvas = make();
  const w = (canvas.width = 384);
  const h = (canvas.height = 1536);
  const c = canvas.getContext("2d");
  if (!c) return canvas;

  c.fillStyle = CREAM;
  c.fillRect(0, 0, w, h);
  // The nose is dipped in coral, with a thin line of it following.
  c.fillStyle = "#ff6f4e";
  c.beginPath();
  c.moveTo(0, 0);
  c.lineTo(w, 0);
  c.lineTo(w, h * 0.115);
  c.quadraticCurveTo(w / 2, h * 0.185, 0, h * 0.115);
  c.closePath();
  c.fill();
  c.strokeStyle = "#ff6f4e";
  c.lineWidth = 9;
  c.beginPath();
  c.moveTo(0, h * 0.142);
  c.quadraticCurveTo(w / 2, h * 0.212, w, h * 0.142);
  c.stroke();

  // The sun, half down.
  const sun = c.createLinearGradient(0, h * 0.4, 0, h * 0.62);
  sun.addColorStop(0, "#ffc65c");
  sun.addColorStop(1, "#ff8a4f");
  c.fillStyle = sun;
  c.beginPath();
  c.arc(w / 2, h * 0.53, w * 0.33, 0, Math.PI * 2);
  c.fill();

  // And the swell coming in under it, darker the nearer it is.
  const bands: [string, number, number, number, number][] = [
    ["#8fd6cd", 0.565, 11, 0.1, 1.1],
    ["#37b7b0", 0.625, 15, 0.42, 1.25],
    ["#1b8a8c", 0.7, 19, 0.75, 1.1],
    [INK, 0.79, 23, 0.2, 1.2],
  ];
  for (const [colour, y, lift, phase, waves] of bands) {
    c.fillStyle = colour;
    swell(c, w, h * y, lift, phase, waves);
    c.strokeStyle = "rgba(255,243,223,0.55)";
    c.lineWidth = 3;
    c.stroke();
  }

  // The stringer: a hair of wood down the middle.
  c.fillStyle = "rgba(92,58,28,0.35)";
  c.fillRect(w / 2 - 1.5, 0, 3, h);
  return canvas;
}

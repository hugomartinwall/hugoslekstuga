"""
Dyning: the swell, solved over the sea floor.

    python scripts/dyning/swell.py BAKE_DIR      (needs terrain.py's height.f32 there)

One wave train of period P comes in from the south. Everything the game
knows about a wave at a place is worked out here, once:

  T  when a crest gets there (s). An eikonal solve, |grad T| = 1/c, with
     c from the full dispersion relation: the crests slow down and bend
     over shallow ground, which is what refraction is.
  H  how high it is there (m). Energy flux along the ray through the
     place, so it shoals and focuses; once broken it decays towards a
     stable bore (Dally, Dean and Dalrymple 1985).
  B  how far it has broken there. -1 a plain swell, 0 the face is
     vertical and the lip lets go, 1 the lip lands, 1 to 2 an open tube,
     3 a wall of white water, 5 spent. It is a clock that starts where
     the ray crosses H = gamma * h, so a wave peels because its rays
     reach the reef one after another. Nothing is told to peel.
  K  how hollow it breaks, 0 (crumbles) to 1 (throws a full lip).
  F  how much white water it leaves behind, 0 to 1.
"""
import sys, os, heapq
import numpy as np
from numba import njit, prange
from scipy import ndimage as ndi

D = sys.argv[1]
G = 9.81
P = 13.0
N = 1024
SIZE = 3072.0
DX = SIZE / N
GAMMA = 0.82
H0 = 3.6

h1 = np.fromfile(os.path.join(D, "height.f32"), np.float32).reshape(1024, 1024).astype(np.float64)
h1 = np.where(h1 > 0.5, h1, ndi.gaussian_filter(h1, 2.5))
hgt = h1
depth = -hgt
ax = (np.arange(N) + 0.5) * DX - SIZE / 2
X, Z = np.meshgrid(ax, ax)


def disp(h):
    w = 2 * np.pi / P
    k = w * w / G / np.sqrt(np.tanh(w * w * h / G))
    for _ in range(30):
        f = G * k * np.tanh(k * h) - w * w
        df = G * np.tanh(k * h) + G * k * h / np.cosh(np.minimum(k * h, 50)) ** 2
        k = k - f / df
    c = w / k
    n = 0.5 * (1 + 2 * k * h / np.sinh(np.minimum(2 * k * h, 50)))
    return c, c * n


heff = np.maximum(depth, 0.9)
c, cg = disp(heff)
# Land lets the front through only slowly, so the wrap round the island comes by water.
c = np.where(depth < 0.0, np.maximum(1.1, c * np.exp(np.minimum(0, depth) * 0.5)), c)
# A breaking wave is steeper and faster than the linear one: c ~ sqrt(g (h + H/2)).
c = c * (1 + 0.16 * np.exp(-heff / 7.0))
cs = ndi.gaussian_filter(c, 2.0)


@njit(cache=True)
def march(c, dx):
    n = c.shape[0]
    T = np.full((n, n), 1e9)
    done = np.zeros((n, n), np.uint8)
    heap = [(0.0, 0, 0)]
    heap.pop()
    for i in range(n):
        T[n - 1, i] = 0.0
        heapq.heappush(heap, (0.0, n - 1, i))
    while heap:
        t, j, i = heapq.heappop(heap)
        if done[j, i]: continue
        done[j, i] = 1
        for dj, di in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            y = j + dj; x = i + di
            if y < 0 or x < 0 or y >= n or x >= n or done[y, x]: continue
            a = 1e9; b = 1e9
            # second order where it can be
            a2 = 0; b2 = 0
            for s in (-1, 1):
                if 0 <= y + s < n and T[y + s, x] < a:
                    a = T[y + s, x]; a2 = s
                if 0 <= x + s < n and T[y, x + s] < b:
                    b = T[y, x + s]; b2 = s
            f = dx / c[y, x]
            A = 0.0; Bq = 0.0; C = -f * f
            if a < 1e8:
                yy = y + 2 * a2
                if 0 <= yy < n and done[yy, x] and done[y + a2, x] and T[yy, x] <= a:
                    tp = (4 * a - T[yy, x]) / 3
                    A += 2.25; Bq += -4.5 * tp; C += 2.25 * tp * tp
                else:
                    A += 1; Bq += -2 * a; C += a * a
            if b < 1e8:
                xx = x + 2 * b2
                if 0 <= xx < n and done[y, xx] and done[y, x + b2] and T[y, xx] <= b:
                    tp = (4 * b - T[y, xx]) / 3
                    A += 2.25; Bq += -4.5 * tp; C += 2.25 * tp * tp
                else:
                    A += 1; Bq += -2 * b; C += b * b
            disc = Bq * Bq - 4 * A * C
            m = min(a, b)
            if disc >= 0:
                v = (-Bq + np.sqrt(disc)) / (2 * A)
                if v < m: v = m + f
                if a < 1e8 and b < 1e8 and v < max(a, b): v = m + f
            else:
                v = m + f
            if v < T[y, x]:
                T[y, x] = v
                heapq.heappush(heap, (v, y, x))
    return T


T = march(cs, DX)
Ts = ndi.gaussian_filter(T, 3.2)
gz, gx = np.gradient(Ts, DX)
m = np.hypot(gx, gz) + 1e-9
nx, nz = gx / m, gz / m
for a in (nx, nz):
    a[:] = ndi.gaussian_filter(a, 2.4)
m = np.hypot(nx, nz) + 1e-9
nx /= m; nz /= m
div = np.gradient(nx, DX, axis=1) + np.gradient(nz, DX, axis=0)
div = np.clip(ndi.gaussian_filter(div, 5), -0.006, 0.02)
edge = np.clip((SIZE / 2 - np.abs(X)) / 160, 0, 1)
div *= edge * edge


def bump(cx, cz, rx, rz, rot=0.0, p=2.0):
    ca, sa = np.cos(np.radians(rot)), np.sin(np.radians(rot))
    u = ((X - cx) * ca + (Z - cz) * sa) / rx
    v = (-(X - cx) * sa + (Z - cz) * ca) / rz
    return np.exp(-(u * u + v * v) ** (p / 2))


# Where the sea stands up more than the ray theory says (what a canyon further out does).
gain = np.ones((N, N))
gain += 2.6 * bump(780, 810, 460, 250, -60, 2.6)
gain += 0.5 * bump(-150, 450, 270, 170, 76)
gain += 0.35 * bump(-600, -120, 260, 520)
hollow = np.full((N, N), 0.35)
hollow = np.maximum(hollow, 1.0 * bump(-150, 450, 330, 170, 76, 4))
hollow = np.maximum(hollow, 0.95 * bump(780, 810, 560, 330, -60, 4))
hollow = np.maximum(hollow, 0.72 * bump(-600, -200, 330, 760, 0, 4))
lag = bump(250, 90, 420, 150, 0, 4)
# What comes over the barrier in pieces finds itself again in the lagoon: one clean swell, this high.
again = 2.4 * bump(265, 110, 250, 165, 0, 6)
hollow = hollow * (1 - lag) + 0.18 * lag


@njit(parallel=True, cache=True)
def rays(depth, c, cg, nx, nz, div, gain, hollow, again, H0, gamma, dx):
    n = depth.shape[0]
    H = np.zeros((n, n)); B = np.full((n, n), -1.0); F = np.zeros((n, n)); K = np.zeros((n, n))
    ds = dx * 0.5
    M = 5200
    for j in prange(n):
        px = np.zeros(M); pz = np.zeros(M)
        for i in range(n):
            x = float(i); y = float(j); m = 0
            while m < M:
                px[m] = x; pz[m] = y; m += 1
                if y >= n - 1.01: break
                ix = int(min(max(x, 0), n - 1.001)); iy = int(min(max(y, 0), n - 1.001))
                fx = min(max(x - ix, 0), 1); fy = min(max(y - iy, 0), 1)
                ax = (nx[iy, ix] * (1 - fx) + nx[iy, ix + 1] * fx) * (1 - fy) + (nx[iy + 1, ix] * (1 - fx) + nx[iy + 1, ix + 1] * fx) * fy
                az = (nz[iy, ix] * (1 - fx) + nz[iy, ix + 1] * fx) * (1 - fy) + (nz[iy + 1, ix] * (1 - fx) + nz[iy + 1, ix + 1] * fx) * fy
                l = np.sqrt(ax * ax + az * az) + 1e-9
                x -= ax / l * 0.5; y -= az / l * 0.5
                if x < 0: x = 0.0
                if x > n - 1: x = n - 1.0
                if y < 0: y = 0.0
            # walk it forward
            iy = int(round(pz[m - 1])); ix = int(round(px[m - 1]))
            E = 1.0 * 1.0
            cg0 = cg[min(iy, n - 1), min(ix, n - 1)]
            flux = cg0 * E
            b = -1.0; broken = False; f = 0.0; kk = 0.0; land = 0.0
            hh = 0.0
            for q in range(m - 1, -1, -1):
                ix = int(px[q]); iy = int(pz[q])
                ix = min(max(ix, 0), n - 2); iy = min(max(iy, 0), n - 2)
                fx = min(max(px[q] - ix, 0), 1); fy = min(max(pz[q] - iy, 0), 1)
                w00 = (1 - fx) * (1 - fy); w10 = fx * (1 - fy); w01 = (1 - fx) * fy; w11 = fx * fy
                d = depth[iy, ix] * w00 + depth[iy, ix + 1] * w10 + depth[iy + 1, ix] * w01 + depth[iy + 1, ix + 1] * w11
                cc = c[iy, ix] * w00 + c[iy, ix + 1] * w10 + c[iy + 1, ix] * w01 + c[iy + 1, ix + 1] * w11
                gg = cg[iy, ix] * w00 + cg[iy, ix + 1] * w10 + cg[iy + 1, ix] * w01 + cg[iy + 1, ix + 1] * w11
                dv = div[iy, ix] * w00 + div[iy, ix + 1] * w10 + div[iy + 1, ix] * w01 + div[iy + 1, ix + 1] * w11
                ga = gain[iy, ix] * w00 + gain[iy, ix + 1] * w10 + gain[iy + 1, ix] * w01 + gain[iy + 1, ix + 1] * w11
                flux *= np.exp(-dv * ds)
                if d < 0.15:
                    land += ds
                    flux *= np.exp(-ds / 5.0)
                want = again[iy, ix]
                if want > 0.05 and not broken and d > 2.9:
                    e = want / (H0 * ga)
                    flux += (e * e * gg - flux) * (1 - np.exp(-ds / 14.0))
                hh = H0 * ga * np.sqrt(max(flux / gg, 0.0))
                dd = max(d, 0.25)
                ratio = hh / (gamma * dd)
                if not broken:
                    # Before it breaks: how near it is to standing up.
                    b = min(0.0, -1.0 + max(0.0, (ratio - 0.42) / 0.58))
                    if ratio >= 1.0:
                        broken = True; b = 0.0
                        kk = hollow[iy, ix]
                else:
                    fall = 1.25 * np.sqrt(2 * 0.95 * max(hh, 0.4) / 9.81)
                    hold = (0.55 + 0.75 * kk) * (1.2 + 0.55 * np.sqrt(max(hh, 0.4)))
                    dt = ds / cc
                    if b < 1: b += dt / fall
                    elif b < 2: b += dt / hold
                    elif b < 3: b += dt / (0.8 * fall + 0.35)
                    else: b += dt / 9.0
                    if b > 5: b = 5.0
                    if b > 0.75 and ratio >= 0.36:
                        f += (1.0 - f) * (1 - np.exp(-ds / 9.0))
                        stable = 0.42 * dd / (H0 * ga)
                        Es = stable * stable
                        fs = Es * gg
                        if flux > fs:
                            rate = 0.13 / max(dd, 1.4)
                            flux = fs + (flux - fs) * np.exp(-rate * ds)
                    if ratio < 0.36 and b >= 3:
                        # Deep enough again: it lets go of its white water and is a swell once more.
                        f *= np.exp(-ds / 22.0)
                        if f < 0.2:
                            broken = False; b = -1.0; f = 0.0
                if d < 0.0 and hh > 0.0:
                    pass
            H[j, i] = hh; B[j, i] = b; F[j, i] = f if broken else 0.0; K[j, i] = kk if broken else hollow[j, i]
            if land > 60: H[j, i] = 0.0
    return H, B, F, K


H, B, F, K = rays(depth, cs, cg, nx, nz, div, gain, hollow, again, H0, GAMMA, DX)

# Where the state changes too fast along a crest there is no room for a lip: let it crumble.
gB = np.gradient(ndi.gaussian_filter(B, 1.0), DX)
along = np.abs(gB[1] * -nz + gB[0] * nx)
K = K * np.clip(1.6 - along / 0.17, 0, 1)
K = ndi.gaussian_filter(K, 2.0)
B = ndi.gaussian_filter(B, 0.8)
H = ndi.gaussian_filter(H, 1.6)
F = ndi.gaussian_filter(F, 1.5)


def ship(path):
    """One file: a header, then planes, each quantised to 16 bits, row-delta coded, deflated."""
    import json, struct, zlib
    planes = []; blobs = []

    def add(name, a, lo, hi):
        q = np.clip(np.round((a - lo) / (hi - lo) * 65535), 0, 65535).astype(np.uint16)
        d = q.copy()
        d[:, 1:] = q[:, 1:] - q[:, :-1]
        d[1:, 0] = q[1:, 0] - q[:-1, 0]
        raw = d.astype("<u2").tobytes()
        b = np.frombuffer(raw, np.uint8).reshape(-1, 2)
        raw = b[:, 0].tobytes() + b[:, 1].tobytes()
        planes.append(dict(name=name, n=a.shape[0], lo=float(lo), hi=float(hi))); blobs.append(raw)

    def half(a):
        return a.reshape(N // 2, 2, N // 2, 2).mean((1, 3))

    def coarse(a):
        # 8-bit is enough for these; the low bits would only cost bytes.
        return np.round(a * 1023) / 1023

    add("height", np.where(hgt > 0, np.round(hgt * 20) / 20, np.round(hgt * 50) / 50), -64, 400)
    add("T", half(Ts), 0, float(np.ceil(half(Ts).max())))
    add("B", np.round(B * 500) / 500, -1, 5)
    add("H", half(np.round(H * 250) / 250), 0, 20)
    add("gx", half(coarse(nx * cs / 25)), -1, 1)
    add("gz", half(coarse(nz * cs / 25)), -1, 1)
    add("K", half(coarse(K)), 0, 1)
    add("F", half(coarse(F)), 0, 1)
    head = json.dumps(dict(v=1, size=SIZE, period=P, planes=planes)).encode()
    head += b" " * (-len(head) % 4)
    z = zlib.compressobj(9, zlib.DEFLATED, -15)
    body = z.compress(b"".join(blobs)) + z.flush()
    with open(path, "wb") as f:
        f.write(b"DYN1" + struct.pack("<I", len(head)) + head + body)
    print("shipped", path, os.path.getsize(path) // 1024, "kB")


if len(sys.argv) > 2:
    ship(sys.argv[2])

if __name__ == "__main__":
    np.savez(os.path.join(D, "raw.npz"), T=Ts, H=H, B=B, F=F, K=K, nx=nx, nz=nz, c=cs, depth=depth)
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    ext = [-1536, 1536, 1536, -1536]
    be = np.gradient(ndi.gaussian_filter(B, 0.8), DX)
    ex, ez = -nz, nx
    Bn = be[1] * nx + be[0] * nz; Be = be[1] * ex + be[0] * ez
    ve = np.where((B > 0.02) & (B < 1.6) & (depth > .5), -cs * Bn / np.where(abs(Be) < 1e-4, 1e-4, Be), np.nan)
    fig, a = plt.subplots(2, 2, figsize=(22, 20))
    for q, (nm, f, kw) in enumerate([("H", H, dict(cmap="turbo", vmin=0, vmax=16)), ("B", B, dict(cmap="nipy_spectral", vmin=-1, vmax=5)), ("|v along| of the peel", np.abs(ve), dict(cmap="turbo", vmin=0, vmax=30)), ("F", F, dict(cmap="magma"))]):
        A = a.flat[q]; im = A.imshow(np.where(depth < 0, np.nan, f), extent=ext, **kw); A.set_title(nm); plt.colorbar(im, ax=A, fraction=.04)
        A.contour(ax, ax, Ts, levels=np.arange(0, 400, 6.5), colors="w", linewidths=.4)
        A.contour(ax, ax, depth, levels=[0, 3, 6, 12, 20, 40], colors="k", linewidths=.4)
    plt.tight_layout(); plt.savefig(os.path.join(D, "swell.png"), dpi=50)
    for nm, bx in dict(mormor=(500, 1000, 480, 1160), strupen=(-280, -90, 260, 660), langdans=(-780, -400, -860, 220), plask=(-20, 460, 10, 230)).items():
        s = (X > bx[0]) & (X < bx[1]) & (Z > bx[2]) & (Z < bx[3]) & np.isfinite(ve)
        q = s & (B < 1)
        print(f"{nm:9s} H {np.percentile(H[q], [10, 50, 90]).round(1) if q.any() else '-'}  c {np.median(cs[q]).round(1) if q.any() else '-'}  peel {np.nanpercentile(np.abs(ve[q]), [10, 25, 50, 75, 90]).round(1) if q.any() else '-'} cells {q.sum()} tube {(s & (B > 1)).sum()} depth {np.median(depth[q]).round(1) if q.any() else '-'}")

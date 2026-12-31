import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from kit import *

M = Module("surf")
X0, X1, Y0, Y1 = -2.9, 4.0, 2.95, 6.65
M.boards("xz", X0, X1, Z_BACK, Z_CUT, Y0, "pine_floor", width=0.14, run="u", lengths=2.2)
M.box((X1 - X0 + 0.32, 0.2, 4.4), ((X0 + X1) / 2, Y0 - 0.12, 0), "pine", skip="t")
M.box((X1 - X0, Y1 - Y0, 0.16), ((X0 + X1) / 2, (Y0 + Y1) / 2, Z_BACK - 0.08), "plaster", tint="#e98a70", bevel=0)
M.box((0.16, Y1 - Y0, 4.4), (X0 - 0.08, (Y0 + Y1) / 2, 0), "plaster", tint="#e98a70", bevel=0)
M.box((0.16, Y1 - Y0, 4.4), (X1 + 0.08, (Y0 + Y1) / 2, 0), "plaster", tint="#e98a70", bevel=0)
M.box((X1 - X0, 0.1, 4.4), ((X0 + X1) / 2, Y1 + 0.05, 0), "white_wood", bevel=0)
with M.at((-1.6, Y0, -1.2), (0, 25, 0)):
    M.cushion((0.9, 0.3, 0.8), (0, 0.4, 0), "cloth", tint="#2f6f5a")
    M.cushion((0.95, 0.7, 0.25), (0, 0.75, -0.35), "cloth", tint="#2f6f5a")
    for sx in (-1, 1):
        for sz in (-1, 1):
            M.cyl(0.02, 0.25, (sx * 0.38, 0.125, sz * 0.3), "walnut")
with M.part("lamp", origin=(1.9, Y1, -0.6)):
    M.tube([(1.9, Y1, -0.6), (1.9, Y1 - 0.6, -0.6)], 0.006, "black_gloss")
    M.ball(0.36, (1.9, Y1 - 0.95, -0.6), "bulb")
M.light("lamp", (1.9, Y1 - 0.95, -0.6), watts=170, color="#ffc48a", radius=0.33)
M.anchor("lamp", (1.9, Y1 - 0.95, -0.6))
M.finish()

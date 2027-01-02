"""
The yard: what people have put out on the lawn. To the left of the house the
vegetables, the one who minds them, and the cows (yard_left.py); to the right
the tent, the car, the swing and the apple (yard_right.py). Where everything
stands is in garden.py.

    python scripts/house/modules/yard.py --preview /tmp/look.png --cam -8,3,14 --look -8,1,0
    python scripts/house/modules/yard.py --keep
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.dirname(__file__))

from kit import *  # noqa: E402,F403
import yard_left  # noqa: E402
import yard_right  # noqa: E402

M = Module("yard", seed=21)
if "--right" not in sys.argv:  # one half only, while it is being made
    yard_left.build(M)
if "--left" not in sys.argv:
    yard_right.build(M)
M.finish()

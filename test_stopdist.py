"""python -m unittest (the JavaScript comparison runs when node is installed)"""
import json
import math
import shutil
import subprocess
import unittest
from pathlib import Path

from brakecurves import load_equations, load_tables
from stopdist import PRINTED, TRAINS, stop, stopping_distance, stopping_table

HERE = Path(__file__).resolve().parent


class Physics(unittest.TestCase):
    def test_constant_deceleration(self):
        v = 80 / 3.6
        s = stop(80, decel=[(0, 0.9)])
        self.assertAlmostEqual(s.distance_m, v * v / 1.8, places=6)
        self.assertAlmostEqual(s.time_s, v / 0.9, places=6)
        self.assertAlmostEqual(stopping_distance(80, -50, decel=[(0, 0.9)]), v * v / 2 / (0.9 - 9.8 / 50), places=6)
        self.assertAlmostEqual(stopping_distance(80, 0, decel=[(0, 0.9)], delay_s=3), v * v / 1.8 + 3 * v, places=6)

    def test_linear_build_up(self):
        # stops during the ramp: v = v0 - a t^2 / 2T
        v, a, T = 5.0, 0.8, 60
        t = math.sqrt(2 * v * T / a)
        self.assertAlmostEqual(stopping_distance(18, decel=[(0, a)], build_up_s=T, dt=0.01), 2 / 3 * v * t, places=2)

    def test_time_step_is_fine_enough(self):
        for train in TRAINS.values():
            for v, x in [(30, 0), (80, 33), (110, -33)]:
                self.assertAlmostEqual(stopping_distance(v, x, **train) / stopping_distance(v, x, dt=0.01, **train), 1, delta=0.001)

    def test_slowing_down(self):
        train = {"decel": [(0, 0.7), (100, 0.5)]}
        whole = stopping_distance(100, -80, **train)
        parts = stopping_distance(100, -80, to_speed_kph=40, **train) + stopping_distance(40, -80, **train)
        self.assertAlmostEqual(whole, parts, places=1)
        self.assertEqual(stopping_distance(60, to_speed_kph=60, **train), 0)

    def test_runaway_and_bad_input(self):
        for args in [dict(speed_kph=50, grade_1_in_x=-10, decel=[(0, 0.5)]), dict(speed_kph=50, to_speed_kph=60, decel=[(0, 1)]),
                     dict(speed_kph=50, decel=[]), dict(speed_kph=50, decel=[(0, 1)], dt=0)]:
            with self.assertRaises(ValueError):
                stop(**args)

    def test_table_shape(self):
        t = stopping_table([40, 80], [100, 0, -100], decel=[(0, 0.8)])
        self.assertEqual([len(r) for r in t], [4, 4])
        self.assertLess(t[1][1], t[1][3])


class Published(unittest.TestCase):
    def test_trains_match_equations_json(self):
        eqs = {n: e for n, e in load_equations().items() if e["form"] == "stopdist"}
        self.assertEqual(set(eqs), set(TRAINS))
        for n, e in eqs.items():
            self.assertEqual(TRAINS[n], {"decel": list(zip(e["decel_speeds_kph"], e["decel_mps2"])), "build_up_s": e["build_up_s"],
                                         "allowance": e["allowance"], "end_term": e["end_term"]})

    def test_against_published_tables(self):
        for trains, high, low in [(TRAINS, 0.02, 9), (PRINTED, 0.05, 30)]:
            for n, train in trains.items():
                for i, col in load_tables()[n].items():
                    for v, d in col.items():
                        err = abs(stopping_distance(v, 1 / i if i else 0, **train) - d)
                        self.assertLess(err, d * high if v >= 30 else low, (n, v, i))


@unittest.skipUnless(shutil.which("node"), "node is not installed")
class JavaScript(unittest.TestCase):
    def test_same_as_python(self):
        js = """import { TRAINS, PRINTED, stop } from "./stopdist.js"; const o = [];
        for (const [set, trains] of Object.entries({ TRAINS, PRINTED })) for (const n in trains)
          for (const v of [5, 32.5, 70, 115, 130]) for (const x of [33, 200, 0, -75, -33]) for (const toSpeed of [0, 25])
            if (toSpeed <= v) { const r = stop(v, x, { ...trains[n], toSpeed, delay: 1.3 }); o.push([set, n, v, x, toSpeed, r.distance, r.time, r.profile.length]); }
        let threw = 0; for (const f of [() => stop(50, -10, { decel: [[0, .5]] }), () => stop(50, 0, {}), () => stop(NaN, 0, { decel: [[0, 1]] })]) try { f(); } catch (e) { threw += e instanceof RangeError; }
        console.log(JSON.stringify([threw, o]));"""
        out = subprocess.run(["node", "--input-type=module", "-e", js], cwd=HERE, capture_output=True, text=True, check=True).stdout
        threw, cases = json.loads(out)
        self.assertEqual(threw, 3)
        self.assertGreater(len(cases), 500)
        for which, n, v, x, to, d, t, steps in cases:
            s = stop(v, x, to_speed_kph=to, delay_s=1.3, **{"TRAINS": TRAINS, "PRINTED": PRINTED}[which][n])
            self.assertAlmostEqual(s.distance_m, d, places=6)
            self.assertAlmostEqual(s.time_s, t, places=6)
            self.assertEqual(len(s.profile), steps)


if __name__ == "__main__":
    unittest.main()

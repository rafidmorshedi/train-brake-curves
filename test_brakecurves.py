"""python -m unittest"""
import unittest
from brakecurves import equation_distance, load_equations, load_tables, table_distance


class Tests(unittest.TestCase):
    def test_published_values(self):
        for args, d in [(("GE62", 100, 0), 703), (("GE52", 130, -30), 2538), (("GX4M", 170, 0), 1785),
                        (("GE NG-FS-MAX", 130, 30), 629), (("Modified GW40", 115, -33), 5373), (("GW40", 10, 33), 14),
                        (("GB Curve Y", 60 * 1.609344, 0), 514), (("GB Curve D1", 187 * 1.609344, 0), 5214)]:
            self.assertAlmostEqual(table_distance(*args), d, delta=0.5)

    def test_distance_rises_with_speed_and_downgrade(self):
        for name, grades in load_tables().items():
            if name in ("GB Curve A1", "GB Curve B1"):
                continue  # the standard's safety factor changes at 100 mile/h
            for col in grades.values():
                d = [col[v] for v in sorted(col)]
                self.assertEqual(d, sorted(d), name)
            for v in next(iter(grades.values())):
                d = [grades[i][v] for i in sorted(grades, reverse=True)]
                self.assertEqual(d, sorted(d), (name, v))

    def test_equations_match_tables(self):
        for name, eq in load_equations().items():
            for i, col in load_tables()[name].items():
                for v, d in col.items():
                    err = abs(equation_distance(name, v, 1 / i if i else 0) - d)
                    limit = d * eq["error"]["from_30_kph_max_pct"] / 100 if v >= 30 else eq["error"]["below_30_kph_max_m"]
                    self.assertLessEqual(err, limit + 0.6, (name, v, i))

    def test_gb_curves_follow_their_stated_factors(self):
        t = {n[9:]: next(iter(g.values())) for n, g in load_tables().items() if n.startswith("GB")}
        for name, base, low, high in [("A1", "V", 1.1, 1.125), ("A2", "V", 1.15, 1.15), ("B1", "W", 1.1, 1.125), ("B2", "W", 1.15, 1.15),
                                      ("B3", "W", 1.2, 1.2), ("C1", "Y", 1.15, 1.15), ("C2", "Y", 1.2, 1.2)]:
            for v, d in t[name].items():
                self.assertLess(abs(d - t[base][v] / (low if v < 161 else high)), 1, (name, v))

    def test_no_extrapolation(self):
        for args in [("GE62", 116, 0), ("GE62", 100, -25), ("GB Curve V", 60, 100),
                     ("GB Curve D1", 200, 0), ("GB Curve Y", 20, 0)]:
            with self.assertRaises(ValueError):
                table_distance(*args)


if __name__ == "__main__":
    unittest.main()

"""Train stopping distances from digitised Australian and British brake curves.

    from brakecurves import table_distance, equation_distance
    table_distance("GE62", 100, 0)       # 703.0  read from the published table
    table_distance("GE62", 95, -75)      # interpolated between table entries
    equation_distance("GE62", 100, 0)    # 702.3  from the fitted equation

Speeds are km/h. Grades are 1 in X: positive rising, negative falling, 0 level.
Only the standard library is needed.
"""
import csv
import json
from bisect import bisect_right
from functools import lru_cache
from pathlib import Path

from stopdist import G, stopping_distance

DATA = Path(__file__).resolve().parent / "data"
TOL = 0.01  # km/h, so that speeds converted from mile/h match the table


def slope(grade_1_in_x):
    return 0.0 if grade_1_in_x == 0 else 1.0 / grade_1_in_x


def interp(x, xs, ys):
    """Linear interpolation, held constant beyond the ends."""
    if x <= xs[0]:
        return ys[0]
    if x >= xs[-1]:
        return ys[-1]
    k = bisect_right(xs, x) - 1
    f = (x - xs[k]) / (xs[k + 1] - xs[k])
    return ys[k] + f * (ys[k + 1] - ys[k])


@lru_cache(None)
def load_tables():
    out = {}
    with open(DATA / "brake_curves.csv", newline="") as fh:
        for r in csv.DictReader(fh):
            out.setdefault(r["brake_curve"], {}).setdefault(
                slope(float(r["grade_1_in_x"])), {})[float(r["speed_kph"])] = float(
                r["stopping_distance_m"])
    return out


@lru_cache(None)
def load_equations():
    return json.loads((DATA / "equations.json").read_text())["curves"]


def table_distance(curve, speed_kph, grade_1_in_x=0):
    """Published value, or linear interpolation in speed and slope between
    published values. Raises ValueError outside the table (no extrapolation)."""
    grades = load_tables()[curve]
    i, slopes = slope(grade_1_in_x), sorted(grades)
    if not slopes[0] - 1e-12 <= i <= slopes[-1] + 1e-12:
        raise ValueError(f"{curve}: grade 1 in {grade_1_in_x} is outside the table")

    def at(s):
        col = dict(grades[s])
        if min(col) <= 10:  # the GB tables start at 32 or 209 km/h, too far from zero to join up
            col.setdefault(0.0, 0.0)
        v = sorted(col)
        if not v[0] - TOL <= speed_kph <= v[-1] + TOL:
            raise ValueError(f"{curve}: {speed_kph} km/h is outside the table")
        return interp(speed_kph, v, [col[x] for x in v])

    k = min(max(bisect_right(slopes, i + 1e-12) - 1, 0), len(slopes) - 1)
    if abs(slopes[k] - i) < 1e-12 or k == len(slopes) - 1:
        return at(slopes[k])
    f = (i - slopes[k]) / (slopes[k + 1] - slopes[k])
    return at(slopes[k]) + f * (at(slopes[k + 1]) - at(slopes[k]))


def closed_form(eq, speed_kph, i):
    """D = v.t + v^2 / (2 (a(V) + g.i))"""
    if "decel_poly" in eq:
        a = sum(c * speed_kph ** n for n, c in enumerate(eq["decel_poly"]))
    else:
        a = interp(speed_kph, eq["decel_speeds_kph"], eq["decel_mps2"])
    v = speed_kph / 3.6
    return v * eq["t_s"] + v * v / (2 * (a + G * i))


def stopdist_form(eq, speed_kph, grade_1_in_x):
    return stopping_distance(
        speed_kph, grade_1_in_x, build_up_s=eq["build_up_s"], allowance=eq["allowance"], end_term=eq["end_term"],
        decel=list(zip(eq["decel_speeds_kph"], eq["decel_mps2"])))


def equation_distance(curve, speed_kph, grade_1_in_x=0):
    """Distance from the fitted equation. GB equations cover level track and
    their published speeds only, and raise ValueError elsewhere."""
    eq = load_equations()[curve]
    if "level_speeds_kph" in eq:
        lo, hi = eq["level_speeds_kph"]
        if grade_1_in_x or not lo - TOL <= speed_kph <= hi + TOL:
            raise ValueError(f"{curve}: the equation covers level track from {lo} to {hi} km/h")
    if eq["form"] == "closed":
        return closed_form(eq, speed_kph, slope(grade_1_in_x))
    return stopdist_form(eq, speed_kph, grade_1_in_x)

"""STOPDIST: train braking distance by stepping a stop through time.

A Python rebuild of the method behind RailCorp's STOPDIST program, worked out
from the parameters and tables printed in TfNSW TS 04068:1.0. The original
program was not available, so this is not a copy of its code. stopdist.js is
the same model in JavaScript.

    from stopdist import stop, stopping_distance, TRAINS

    stopping_distance(100, -60, **TRAINS["Modified GW16"])      # metres
    stopping_distance(80, 0, decel=[(0, 0.9)], build_up_s=4)    # your own train
    stop(100, 0, to_speed_kph=40, **TRAINS["GW40"]).time_s      # slowing, not stopping

Model: dv/dt = -(a(V) * ramp(t) + g * i)
  a(V)     brake deceleration at speed V, in straight lines between the points
           in `decel` and constant beyond them. Include rolling resistance.
  ramp(t)  0 until delay_s, then rises linearly to 1 over build_up_s
  i        slope, 1/X, positive when rising

Speeds are km/h, distances m, times s. Grades are 1 in X: positive rising,
negative falling, 0 level. Only the standard library is needed.
"""
from collections import namedtuple

G = 9.8  # m/s2; the value that reproduces the TfNSW tables

Stop = namedtuple("Stop", "distance_m time_s profile")
Stop.__doc__ = """distance_m includes the allowance and end term.
profile is [(time_s, speed_kph, distance_m), ...] before either is applied."""


def _train(build_up_s, a1, a45, a115, allowance, end_term):
    return {"decel": [(1, a1), (45, a45), (115, a115)], "build_up_s": build_up_s,
            "allowance": allowance, "end_term": end_term}


# Fitted to the published tables (same values as data/equations.json).
TRAINS = {
    "Modified GW16": _train(26.33, 0.7447, 0.6323, 0.4871, 1.1501, 2.587),
    "Modified GW30": _train(48.84, 0.7529, 0.6291, 0.4885, 1.1497, 1.871),
    "Modified GW40": _train(60.36, 0.7401, 0.6321, 0.4892, 1.1477, 1.972),
    "GW10": _train(55.77, 0.669, 0.5021, 0.3486, 1.1448, 2.616),
    "GW11": _train(59.12, 1.1772, 1.0636, 0.9373, 1.1426, 3.925),
    "GW16": _train(30.33, 0.7974, 0.6322, 0.4884, 1.1461, 3.232),
    "GW30": _train(57.18, 0.7911, 0.6364, 0.4906, 1.1442, 2.847),
    "GW40": _train(69.1, 0.7617, 0.6351, 0.4911, 1.1459, 2.45),
    "GW50": _train(83.26, 0.7635, 0.6351, 0.4916, 1.1463, 2.36),
}

# As printed in TS 04068. These give distances up to 5% shorter than the
# published tables from 30 km/h up, and up to 30 m shorter below that.
PRINTED = {
    "Modified GW16": _train(26.5, 0.83, 0.63, 0.49, 1.15, 0),
    "Modified GW30": _train(49, 0.83, 0.63, 0.49, 1.15, 0),
    "Modified GW40": _train(60, 0.8, 0.63, 0.49, 1.15, 0),
}


def _decel_at(points, speed_kph):
    if speed_kph <= points[0][0]:
        return points[0][1]
    for (v0, a0), (v1, a1) in zip(points, points[1:]):
        if speed_kph <= v1:
            return a0 + (a1 - a0) * (speed_kph - v0) / (v1 - v0)
    return points[-1][1]


def stop(speed_kph, grade_1_in_x=0, *, decel, build_up_s=0, delay_s=0, allowance=1,
         end_term=0, to_speed_kph=0, dt=0.25, g=G):
    """Brake from speed_kph to to_speed_kph. Returns a Stop.

    decel       [(speed_kph, m/s2), ...] at full braking
    build_up_s  time for the brake to rise from nothing to full
    delay_s     time before the brake starts to act
    allowance   factor on the distance, such as 1.15 for 15%
    end_term    small correction used by the fitted trains; adds
                end_term / (a + g*i) metres to a full stop, a at lowest speed
    Raises ValueError if the train cannot slow down on the grade.
    """
    points = sorted(tuple(p) for p in decel)
    if not points or dt <= 0 or build_up_s < 0 or delay_s < 0:
        raise ValueError("decel needs a point, dt must be positive, and times cannot be negative")
    if not 0 <= to_speed_kph <= speed_kph:
        raise ValueError("speeds must satisfy 0 <= to_speed_kph <= speed_kph")
    pull = g / grade_1_in_x if grade_1_in_x else 0.0
    v, target, s, t = speed_kph / 3.6, to_speed_kph / 3.6, 0.0, 0.0
    profile = [(t, speed_kph, s)]
    while v > target:
        on = t + dt / 2 - delay_s
        ramp = 0.0 if on <= 0 else 1.0 if on >= build_up_s else on / build_up_s
        a = _decel_at(points, v * 3.6) * ramp + pull
        if ramp == 1 and a <= 0:
            raise ValueError(f"the brakes cannot slow this train on 1 in {grade_1_in_x}")
        nv = v - a * dt
        if nv <= target:
            s += (v * v - target * target) / (2 * a)
            t += (v - target) / a
            v = target
        else:
            s += (v + nv) / 2 * dt
            v, t = nv, t + dt
        profile.append((t, v * 3.6, s))
    distance = allowance * s
    if end_term and to_speed_kph == 0 and speed_kph > 0:
        distance += end_term / (points[0][1] + pull)
    return Stop(distance, t, profile)


def stopping_distance(speed_kph, grade_1_in_x=0, **train):
    """Distance in metres. Takes the same arguments as stop()."""
    return stop(speed_kph, grade_1_in_x, **train).distance_m


def stopping_table(speeds_kph, grades_1_in_x, **train):
    """Rows of [speed, distance on each grade], like the tables in a standard."""
    return [[v] + [stopping_distance(v, x, **train) for x in grades_1_in_x] for v in speeds_kph]

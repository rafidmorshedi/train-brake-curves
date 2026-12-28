"""Rebuild data/*.csv, data/equations.json and docs/data.js.

    pip install numpy scipy openpyxl
    python scripts/build.py
"""
import csv, json, sys
from pathlib import Path
import numpy as np
import openpyxl
from scipy.optimize import least_squares

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]
import tables as T
import brakecurves as bc

ARTC = "ARTC ESD-05-03"
TF = "TfNSW TS 04068:1.0"
GB = "GB GMRT2043 (withdrawn), via andypi.co.uk"
URL = {ARTC: "https://extranet.artc.com.au/docs/eng/signal/procedures/design/ESD-05-03.pdf",
       TF: "https://standards.transport.nsw.gov.au/_entity/annotation/4975dec6-a435-ed11-9db1-000d3ae011f9",
       GB: "https://andypi.co.uk/2018/08/14/python-for-mechanical-engineers-rail-brake-distance-calculations/"}
P, F = T.GRADES_PASSENGER, T.GRADES_FREIGHT

# name: (type, description, source, figure)
META = {
 "GE52": ("passenger", "Suburban set, crush load, trip stop, maximum distance", TF, "Figure 5"),
 "GE52A": ("passenger", "Suburban set, trip stop, average distance", TF, "Figure 7"),
 "GE62": ("passenger", "Suburban set, full service EP brake, maximum distance", TF, "Figure 9"),
 "GX2M": ("passenger", "XPT, full seated load, trip stop, maximum distance", TF, "Figure 13"),
 "GX4M": ("passenger", "XPT, full seated load, full service EP brake, maximum distance", TF, "Figure 17"),
 "GE NG-FS-MAX": ("passenger", "M set \"New Generation Train\", full service, degraded condition, maximum distance", TF, "Figure 19"),
 "Modified GW16": ("freight", "3/4 loaded Superfreighter, 2010 t, 900 m", TF, "Figure 1"),
 "Modified GW30": ("freight", "3/4 loaded Superfreighter, 2760 t, 1280 m", TF, "Figure 2"),
 "Modified GW40": ("freight", "3/4 loaded Superfreighter, 3480 t, 1600 m", TF, "Figure 3"),
 "MSP120": ("passenger", "Self-propelled passenger train, up to 120 km/h", ARTC, ""),
 "HSP160": ("passenger", "XPT, up to 160 km/h", ARTC, ""),
 "GW10": ("freight", "Loaded coal train, up to 80 km/h", ARTC, ""),
 "GW11": ("freight", "Empty coal train", ARTC, ""),
 "GW16": ("freight", "Superfreighter, 680 m", ARTC, ""),
 "GW30": ("freight", "Superfreighter, 1200 m, 2760 t", ARTC, ""),
 "GW40": ("freight", "Superfreighter, 1500 m, 3480 t", ARTC, ""),
 "GW50": ("freight", "Superfreighter, 1800 m, loaded containers", ARTC, ""),
 "GB Curve V": ("unverified", "Maximum distance on level track; values copied from a blog post, not checked against the standard", GB, "Appendix A"),
}

rows = {}
for name, tab in [("GE52", T.GE52), ("GE52A", T.GE52A), ("GE62", T.GE62), ("GX2M", T.GX2M),
                  ("GX4M", T.GX4M), ("GE NG-FS-MAX", T.GENGFSMAX)]:
    rows[name] = [(r[1], g, d) for r in tab for g, d in zip(P, r[2:])]
for name, tab in [("Modified GW16", T.GW16M), ("Modified GW30", T.GW30M), ("Modified GW40", T.GW40M)]:
    rows[name] = [(r[0], g, d) for r in tab for g, d in zip(F, r[1:])]
ws = openpyxl.load_workbook(ROOT / "ESD-05-03_brake_tables.xlsx", data_only=True).worksheets[0]
for c, v, g, d in ws.iter_rows(min_row=2, values_only=True):
    if c:
        rows.setdefault(c, []).append((v, 0 if g == "Level" else int(g), d))
MPH, CV = [20, 25, 30, 35, 40, 45, 50, 55, 60, 65, 70], [195, 281, 401, 532, 669, 829, 916, 990, 1058, 1116, 1218]
rows["GB Curve V"] = [(round(m * 1.609344, 1), 0, d) for m, d in zip(MPH, CV)]
assert set(rows) == set(META)

HEAD = ["brake_curve", "speed_kph", "grade_1_in_x", "stopping_distance_m"]
def write(fn, names):
    with open(ROOT / "data" / fn, "w", newline="") as fh:
        w = csv.writer(fh, lineterminator="\n"); w.writerow(HEAD)
        for n in names:
            for r in rows[n]: w.writerow([n, *r])
write("brake_curves.csv", META)
for fn, src in [("artc_esd-05-03.csv", ARTC), ("tfnsw_ts-04068.csv", TF), ("gb_curve_v_unverified.csv", GB)]:
    write(fn, [n for n in META if META[n][2] == src])
with open(ROOT / "data" / "curves.csv", "w", newline="") as fh:
    w = csv.writer(fh, lineterminator="\n")
    w.writerow(["brake_curve", "type", "description", "source", "figure", "source_url"])
    for n, m in META.items(): w.writerow([n, *m, URL[m[2]]])

# ---- equations -------------------------------------------------------------
def arr(n):
    V, X, D = np.array(rows[n], float).T
    return V, np.array([bc.slope(x) for x in X]), D

def closed(n, t, tab=None, poly=None):
    e = {"form": "closed", "t_s": t}
    if poly: e["decel_poly"] = poly
    else: e.update(decel_speeds_kph=[r[1] for r in tab], decel_mps2=[r[0] for r in tab])
    return e

def fit_closed(n):
    V, i, D = arr(n)
    def f(p):
        a = p[1] + p[2]*V/100 + p[3]*(V/100)**2 + p[4]*(V/100)**3
        v = V/3.6
        return (v*p[0] + v*v/(2*(a + bc.G*i)) - D) / (1 + .01*D)
    p = least_squares(f, [1, .7, 0, 0, 0]).x
    return closed(n, round(p[0], 3), poly=[float(f"{c/100**k:.5g}") for k, c in enumerate(p[1:])])

def sim(V, i, p, dt=.25):
    v, s, t = V/3.6, np.zeros_like(V), 0
    live = v > 0
    while live.any() and t < 900:
        a = np.interp(v*3.6, [1, 45, 115], p[1:4]) * min(1, (t+dt/2)/p[0]) + bc.G*i
        nv = v - a*dt; end = live & (nv <= 0)
        s = np.where(end, s + v*v/(2*np.maximum(a, 1e-6)), np.where(live, s + (v+np.maximum(nv, 0))/2*dt, s))
        v = np.where(live, np.maximum(nv, 0), 0); live = live & ~end; t += dt
    return p[4]*s + p[5]/np.maximum(p[1] + bc.G*i, .05)

def fit_freight(n):
    V, i, D = arr(n)
    f = lambda p: (sim(V, i, p) - D) / (2 + .01*D)
    s = min((least_squares(f, [t, .83, .63, .49, 1.15, 3], x_scale=[t, .8, .6, .5, 1, 3],
             bounds=([1, .2, .2, .2, .9, 0], [150, 2, 2, 2, 1.6, 30])) for t in (25, 55)), key=lambda s: s.cost)
    p = [float(x) for x in s.x]
    return {"form": "stopdist", "build_up_s": round(p[0], 2), "decel_speeds_kph": [1, 45, 115],
            "decel_mps2": [round(x, 4) for x in p[1:4]], "allowance": round(p[4], 4), "end_term": round(p[5], 3)}

def published_poly(*c, factor=.924*.8):
    return [float(f"{x*factor:.10g}") for x in c]

EQ = {
 "GE52": closed("GE52", 1.2, T.GE52), "GE52A": closed("GE52A", 1.2, T.GE52A), "GE62": closed("GE62", 1.0, T.GE62),
 "GE NG-FS-MAX": closed("GE NG-FS-MAX", .8, T.GENGFSMAX),
 "GX2M": closed("GX2M", 1.75, poly=published_poly(.375532230300752, .024562565538061, -.000292257854427, .000001398416892, -.000000002436861)),
 "GX4M": closed("GX4M", 1.75, poly=published_poly(.687805657879719, .016074354145492, -.000242326016699, .000001400697102, -.000000002889141)),
 "MSP120": fit_closed("MSP120"), "HSP160": fit_closed("HSP160"),
}
for n, m in META.items():
    if m[0] == "freight": EQ[n] = fit_freight(n)
EQ = {n: EQ[n] for n in META if n in EQ}
for n, e in EQ.items():
    f = bc.closed_form if e["form"] == "closed" else bc.stopdist
    L = [(v, d, f(e, v, bc.slope(g)) - d) for v, g, d in rows[n]]
    hi = [(abs(r)/d, abs(r)) for v, d, r in L if v >= 30]
    e["error"] = {"from_30_kph_max_pct": round(100*max(h[0] for h in hi), 1),
                  "from_30_kph_mean_pct": round(100*sum(h[0] for h in hi)/len(hi), 2),
                  "from_30_kph_max_m": round(max(h[1] for h in hi), 1),
                  "below_30_kph_max_m": round(max(abs(r) for v, d, r in L if v < 30), 1)}
    print(f"{n:14s} {e['form']:8s} {e['error']}")
forms = {
 "closed": "D = v*t + v^2 / (2*(a(V) + 9.8*i)); v = V/3.6 m/s, i = slope (1/X, rising positive), a(V) from decel_poly (ascending powers of V in km/h) or by linear interpolation of decel_mps2 over decel_speeds_kph",
 "stopdist": "dv/dt = -(a(V)*min(1, t/build_up_s) + 9.8*i) from V to 0, s = integral of v; D = allowance*s + end_term/(a_first + 9.8*i); a(V) by linear interpolation, a_first = first entry of decel_mps2"}
(ROOT / "data" / "equations.json").write_text(json.dumps({"forms": forms, "curves": EQ}, indent=1) + "\n")

site = {"curves": {}}
for n, m in META.items():
    sp = sorted({r[0] for r in rows[n]}); gr = sorted({r[1] for r in rows[n]}, key=bc.slope, reverse=True)
    look = {(v, g): d for v, g, d in rows[n]}
    assert len(look) == len(sp)*len(gr) == len(rows[n]), n
    site["curves"][n] = {"type": m[0], "desc": m[1], "source": m[2], "figure": m[3], "url": URL[m[2]],
                         "speeds": sp, "grades": gr, "d": [[look[v, g] for g in gr] for v in sp], "eq": EQ.get(n)}
(ROOT / "docs").mkdir(exist_ok=True)
(ROOT / "docs" / "data.js").write_text("// Generated by scripts/build.py\nconst BRAKE_DATA = " + json.dumps(site, separators=(",", ":")) + ";\n")
print({n: len(r) for n, r in rows.items()}, sum(map(len, rows.values())))

# train-brake-curves

Train stopping distances (brake curves) from Australian and British rail standards, as CSV files and equations, with a rebuild of the STOPDIST braking model in Python and JavaScript.

Railway standards usually publish brake curves as scanned graphs and tables. This repository makes them usable in signalling design, operations planning and track design tools without digitising them again.

**Website:** https://rafidmorshedi.github.io/train-brake-curves/ (calculator, comparison charts, equations)

These tables should be read with the notes in the standard they came from. Check the current standard before using a distance in design or operations.

## Files

| File | Contents |
|---|---|
| `data/brake_curves.csv` | All curves |
| `data/tfnsw_ts-04068.csv` | TfNSW curves only |
| `data/artc_esd-05-03.csv` | ARTC curves only |
| `data/gb_gmrt2045.csv` | GB curves only, with speeds in mile/h as published and a flag for guidance values |
| `data/curves.csv` | Description and source of each curve |
| `data/equations.json` | Equation parameters and their error against the tables |
| `stopdist.py`, `stopdist.js` | The STOPDIST braking model, no dependencies |
| `brakecurves.py` | Table lookup and equations in Python, standard library only |
| `scripts/` | Transcribed tables and the script that rebuilds `data/` and `docs/data.js` |
| `docs/` | The website |
| `ESD-05-03_brake_tables.xlsx` | The original ARTC workbook |

## Data dictionary

| Column | Description |
|---|---|
| `brake_curve` | Name of the brake curve |
| `speed_kph` | Speed in kilometres per hour |
| `grade_1_in_x` | Grade as 1 in x. 33 means 1 m of rise in 33 m. Negative is falling. 0 is level |
| `stopping_distance_m` | Stopping distance in metres |

## STOPDIST

`stopdist` works out a braking distance by stepping a stop through time. The brakes build up over a set time and deceleration varies with speed, which suits long freight trains where a single average deceleration does not work. The Python and JavaScript versions give the same answers.

```
pip install git+https://github.com/rafidmorshedi/train-brake-curves
npm install github:rafidmorshedi/train-brake-curves
```

```python
from stopdist import stop, stopping_distance, stopping_table, TRAINS

stopping_distance(100, -60, **TRAINS["Modified GW16"])     # 1685 m on 1 in 60 falling
stopping_distance(80, 0, decel=[(0, 0.9)], build_up_s=4)   # 318 m, your own train
stop(100, 0, to_speed_kph=40, **TRAINS["GW40"])            # slowing to 40: distance_m, time_s, profile
stopping_table([40, 80], [100, 0, -100], **TRAINS["GW10"])
```

```js
import { stop, stoppingDistance, stoppingTable, TRAINS } from "stopdist";
// or, in a web page:
// import { ... } from "https://cdn.jsdelivr.net/gh/rafidmorshedi/train-brake-curves@main/stopdist.js";

stoppingDistance(100, -60, TRAINS["Modified GW16"]);
stoppingDistance(80, 0, { decel: [[0, 0.9]], buildUp: 4 });
stop(100, 0, { ...TRAINS.GW40, toSpeed: 40 });             // distance, time, profile
```

| Python | JavaScript | Meaning |
|---|---|---|
| `decel` | `decel` | Pairs of speed (km/h) and full-brake deceleration (m/s²), including rolling resistance |
| `build_up_s` | `buildUp` | Time for the brakes to rise from nothing to full |
| `delay_s` | `delay` | Time before the brakes start to act |
| `allowance` | `allowance` | Factor on the distance, such as 1.15 for 15% |
| `end_term` | `endTerm` | Small correction used by the fitted trains. Leave it out for your own |
| `to_speed_kph` | `toSpeed` | Speed to slow to. The default is a full stop |

`TRAINS` holds nine freight trains fitted to the ARTC and TfNSW tables. `PRINTED` holds the three sets of parameters printed in TS 04068, which give distances up to 5% shorter than that standard's own tables from 30 km/h up.

RailCorp's original program was not available. This is a rebuild from its printed inputs and outputs, not a copy of its code.

## Table lookup

From a clone of this repository:

```python
from brakecurves import table_distance, equation_distance

table_distance("GE62", 100, 0)      # 703.0, the published value
table_distance("GE62", 95, -75)     # 819.6, interpolated on 1 in 75 falling
equation_distance("GE62", 100, 0)   # 702.3, from the equation
```

`table_distance` raises `ValueError` outside the published speeds and grades. Run the tests with `python -m unittest`.

## Equations

v is speed in m/s, V is speed in km/h, and i is the slope (1/X, positive when rising). Every equation is within 2% of its table from 30 km/h up.

**Passenger curves:** `D = v·t + v² / (2·(a(V) + 9.8·i))`

`a(V)` is the average deceleration for a stop from V. For the TfNSW curves it is the deceleration printed in the standard. For MSP120 and HSP160 it is fitted. `t` is half the brake fill time.

**Freight curves:** deceleration builds up linearly over a set time as the brakes apply along the train, so the stop is stepped through time:

`dv/dt = −(a(V)·min(1, t/T) + 9.8·i)`, then `D = allowance·s + end_term/(a₁ + 9.8·i)`

This is the `stopdist` model. TS 04068 prints decelerations at 1, 45 and 115 km/h, a build-up time and a 15% allowance for its three freight curves. The end term and the final parameter values are fitted. The end term is a small correction with no published basis.

**GB curves:** Y, C1, C2 and D1 use the passenger form on level track, with fitted `a(V)`. V and W have no equation because they are signal spacings with flat steps. A1, A2 and B1 to B3 are fixed ratios of them:

| Curve | Up to 100 mile/h | Above 100 mile/h |
|---|---|---|
| A1, B1 | V / 1.1, W / 1.1 | V / 1.125, W / 1.125 |
| A2, B2 | V / 1.15, W / 1.15 | same |
| B3 | W / 1.2 | same |
| C1, C2 | Y / 1.15, Y / 1.2 | same |

## Sources and status

- [x] [ARTC ESD-05-03](https://extranet.artc.com.au/docs/eng/signal/procedures/design/ESD-05-03.pdf): MSP120, HSP160, GW10, GW11, GW16, GW30, GW40, GW50
- [x] [TfNSW TS 04068:1.0, RSU Appendix C](https://standards.transport.nsw.gov.au/search-standard-specific/?id=TBA%20-%200002393:2022) (formerly T HR RS 00830 ST): GE52, GE52A, GE62, GX2M, GX4M, GE NG-FS-MAX, Modified GW16, GW30 and GW40
- [x] [RSSB GMRT2045 Issue 4](https://www.rssb.co.uk/standards-catalogue/CatalogueItem/GMRT2045-Iss-4), Appendix A: GB Curves V, A1, A2, W, B1, B2, B3, Y, C1, C2 and D1

## Notes on GMRT2045

- All GB curves are for level track.
- V, W and Y are signal spacing distances, not train performance. V is also the service braking limit for freight trains.
- The standard gives the B and C curves below 40 mile/h for guidance only, and trains must meet Curve W or Y there. These rows are marked in `data/gb_gmrt2045.csv`.
- A1 and B1 are shorter at 105 mile/h than at 100 mile/h because the safety factor changes.

## Notes on TS 04068

- The TfNSW values were transcribed from the tables in the standard, not traced from the graphs. The passenger tables were checked against the printed decelerations. The freight tables were checked for smoothness and against the STOPDIST model.
- The equations printed under the GX2M and GX4M tables use a mass factor of 0.931. The tables match 0.924, which is the factor also stated on the same pages.
- The GX4M page states a fill time correction of 1.6 seconds. The table matches 3.5 seconds.
- At 10 km/h the GE52 and GE52A tables are 1 to 2 m longer than their printed decelerations give.

The data here follows the printed tables in each case.

## Updating the website

The site is the `docs/` folder, published from the `gh-pages` branch. After committing a change to `docs/` on `main`:

```
git subtree push --prefix docs origin gh-pages
```

## Licence

MIT for the code (see `LICENSE`). The standards belong to their publishers. The website uses the Overpass typeface under the SIL Open Font License.

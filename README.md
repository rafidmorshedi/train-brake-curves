# train-brake-curves

Train stopping distances (brake curves) from Australian rail standards, as CSV files and equations.

Railway standards usually publish brake curves as scanned graphs and tables. This repository makes them usable in signalling design, operations planning and track design tools without digitising them again.

**Website:** https://rafidmorshedi.github.io/train-brake-curves/ (calculator, comparison charts, equations)

These tables should be read with the notes in the standard they came from. Check the current standard before using a distance in design or operations.

## Files

| File | Contents |
|---|---|
| `data/brake_curves.csv` | All curves |
| `data/tfnsw_ts-04068.csv` | TfNSW curves only |
| `data/artc_esd-05-03.csv` | ARTC curves only |
| `data/gb_curve_v_unverified.csv` | One GB curve from a secondary source, unverified |
| `data/curves.csv` | Description and source of each curve |
| `data/equations.json` | Equation parameters and their error against the tables |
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

## Python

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

This follows the parameters printed for RailCorp's STOPDIST program: decelerations at 1, 45 and 115 km/h, a build-up time and a 15% allowance. The original program was not available, so the end term and the final parameter values are fitted. The end term is a small correction with no published basis.

## Sources and status

- [x] [ARTC ESD-05-03](https://extranet.artc.com.au/docs/eng/signal/procedures/design/ESD-05-03.pdf): MSP120, HSP160, GW10, GW11, GW16, GW30, GW40, GW50
- [x] [TfNSW TS 04068:1.0, RSU Appendix C](https://standards.transport.nsw.gov.au/search-standard-specific/?id=TBA%20-%200002393:2022) (formerly T HR RS 00830 ST): GE52, GE52A, GE62, GX2M, GX4M, GE NG-FS-MAX, Modified GW16, GW30 and GW40
- [ ] [RSSB GMRT2045 Issue 4](https://www.rssb.co.uk/standards-catalogue/CatalogueItem/GMRT2045-Iss-4) (GB): not digitised. Only Curve V of the withdrawn GMRT2043 is included, copied from a [blog post](https://andypi.co.uk/2018/08/14/python-for-mechanical-engineers-rail-brake-distance-calculations/)

## Notes on TS 04068

- The TfNSW values were transcribed from the tables in the standard, not traced from the graphs. The passenger tables were checked against the printed decelerations. The freight tables were checked for smoothness and against the STOPDIST model.
- The equations printed under the GX2M and GX4M tables use a mass factor of 0.931. The tables match 0.924, which is the factor also stated on the same pages.
- The GX4M page states a fill time correction of 1.6 seconds. The table matches 3.5 seconds.
- At 10 km/h the GE52 and GE52A tables are 1 to 2 m longer than their printed decelerations give.

The data here follows the printed tables in each case.

## Licence

MIT for the code (see `LICENSE`). The standards belong to their publishers. The website uses the Overpass typeface under the SIL Open Font License.

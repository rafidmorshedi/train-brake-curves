/**
 * STOPDIST: train braking distance by stepping a stop through time.
 *
 * A JavaScript rebuild of the method behind RailCorp's STOPDIST program, worked
 * out from the parameters and tables printed in TfNSW TS 04068:1.0. The original
 * program was not available, so this is not a copy of its code. stopdist.py is
 * the same model in Python. ES module, no dependencies, browser or Node.
 *
 *   import { stop, stoppingDistance, TRAINS } from "./stopdist.js";
 *
 *   stoppingDistance(100, -60, TRAINS["Modified GW16"]);           // metres
 *   stoppingDistance(80, 0, { decel: [[0, 0.9]], buildUp: 4 });    // your own train
 *   stop(100, 0, { ...TRAINS.GW40, toSpeed: 40 }).time;            // slowing, not stopping
 *
 * Model: dv/dt = -(a(V) * ramp(t) + g * i)
 *   a(V)     brake deceleration at speed V, in straight lines between the points
 *            in `decel` and constant beyond them. Include rolling resistance.
 *   ramp(t)  0 until `delay`, then rises linearly to 1 over `buildUp`
 *   i        slope, 1/X, positive when rising
 *
 * Speeds are km/h, distances m, times s. Grades are 1 in X: positive rising,
 * negative falling, 0 level.
 */

/** m/s2; the value that reproduces the TfNSW tables. */
export const G = 9.8;

const train = (buildUp, a1, a45, a115, allowance, endTerm) =>
  ({ decel: [[1, a1], [45, a45], [115, a115]], buildUp, allowance, endTerm });

/** Fitted to the published tables (same values as data/equations.json). */
export const TRAINS = {
  "Modified GW16": train(26.33, 0.7447, 0.6323, 0.4871, 1.1501, 2.587),
  "Modified GW30": train(48.84, 0.7529, 0.6291, 0.4885, 1.1497, 1.871),
  "Modified GW40": train(60.36, 0.7401, 0.6321, 0.4892, 1.1477, 1.972),
  "GW10": train(55.77, 0.669, 0.5021, 0.3486, 1.1448, 2.616),
  "GW11": train(59.12, 1.1772, 1.0636, 0.9373, 1.1426, 3.925),
  "GW16": train(30.33, 0.7974, 0.6322, 0.4884, 1.1461, 3.232),
  "GW30": train(57.18, 0.7911, 0.6364, 0.4906, 1.1442, 2.847),
  "GW40": train(69.1, 0.7617, 0.6351, 0.4911, 1.1459, 2.45),
  "GW50": train(83.26, 0.7635, 0.6351, 0.4916, 1.1463, 2.36),
};

/**
 * As printed in TS 04068. These give distances up to 5% shorter than the
 * published tables from 30 km/h up, and up to 30 m shorter below that.
 */
export const PRINTED = {
  "Modified GW16": train(26.5, 0.83, 0.63, 0.49, 1.15, 0),
  "Modified GW30": train(49, 0.83, 0.63, 0.49, 1.15, 0),
  "Modified GW40": train(60, 0.8, 0.63, 0.49, 1.15, 0),
};

function decelAt(points, speed) {
  if (speed <= points[0][0]) return points[0][1];
  for (let k = 1; k < points.length; k++) {
    const [v0, a0] = points[k - 1], [v1, a1] = points[k];
    if (speed <= v1) return a0 + (a1 - a0) * (speed - v0) / (v1 - v0);
  }
  return points[points.length - 1][1];
}

/**
 * Brake from `speed` to `toSpeed`.
 *
 * @param {number} speed km/h
 * @param {number} grade 1 in X, positive rising, negative falling, 0 level
 * @param {object} options
 * @param {[number, number][]} options.decel [speed km/h, m/s2] pairs at full braking
 * @param {number} [options.buildUp] seconds for the brake to rise from nothing to full
 * @param {number} [options.delay] seconds before the brake starts to act
 * @param {number} [options.allowance] factor on the distance, such as 1.15 for 15%
 * @param {number} [options.endTerm] small correction used by the fitted trains; adds
 *   endTerm / (a + g*i) metres to a full stop, with a at the lowest speed
 * @param {number} [options.toSpeed] km/h to slow to
 * @param {number} [options.dt] time step, seconds
 * @param {number} [options.g] gravity, m/s2
 * @returns {{distance: number, time: number, profile: [number, number, number][]}}
 *   distance includes the allowance and end term; profile is [time, speed, distance]
 *   before either is applied
 * @throws {RangeError} if the train cannot slow down on the grade
 */
export function stop(speed, grade = 0, options = {}) {
  const { decel, buildUp = 0, delay = 0, allowance = 1, endTerm = 0, toSpeed = 0, dt = 0.25, g = G } = options;
  if (!decel?.length || !(dt > 0) || !(buildUp >= 0) || !(delay >= 0))
    throw new RangeError("decel needs a point, dt must be positive, and times cannot be negative");
  if (!(toSpeed >= 0 && toSpeed <= speed && speed < Infinity)) throw new RangeError("speeds must satisfy 0 <= toSpeed <= speed");
  const points = [...decel].sort((p, q) => p[0] - q[0]);
  const pull = grade ? g / grade : 0, target = toSpeed / 3.6;
  let v = speed / 3.6, s = 0, t = 0;
  const profile = [[t, speed, s]];
  while (v > target) {
    const on = t + dt / 2 - delay;
    const ramp = on <= 0 ? 0 : on >= buildUp ? 1 : on / buildUp;
    const a = decelAt(points, v * 3.6) * ramp + pull;
    if (ramp === 1 && !(a > 0)) throw new RangeError(`the brakes cannot slow this train on 1 in ${grade}`);
    const nv = v - a * dt;
    if (nv <= target) {
      s += (v * v - target * target) / (2 * a);
      t += (v - target) / a;
      v = target;
    } else {
      s += (v + nv) / 2 * dt;
      v = nv;
      t += dt;
    }
    profile.push([t, v * 3.6, s]);
  }
  let distance = allowance * s;
  if (endTerm && toSpeed === 0 && speed > 0) distance += endTerm / (points[0][1] + pull);
  return { distance, time: t, profile };
}

/** Distance in metres. Takes the same arguments as stop(). */
export const stoppingDistance = (speed, grade = 0, options = {}) => stop(speed, grade, options).distance;

/** Rows of [speed, distance on each grade], like the tables in a standard. */
export const stoppingTable = (speeds, grades, options) =>
  speeds.map(v => [v, ...grades.map(x => stoppingDistance(v, x, options))]);

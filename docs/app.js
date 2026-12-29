"use strict";
const C = BRAKE_DATA.curves, NAMES = Object.keys(C), $ = id => document.getElementById(id);
const SLOTS = 6, V_MAX = 300, slope = x => x === 0 ? 0 : 1 / x;
const st = { v: 100, dir: 0, x: 100, allow: 0, sel: ["GE62", "GX4M", "Modified GW16"], view: "compare", fam: "GE62" };
let slot = {}; // curve -> colour slot, kept while the curve stays selected

const el = (tag, props = {}, ...kids) => { const n = document.createElement(tag); Object.assign(n, props); n.append(...kids); return n; };
const svg = (tag, a = {}, text) => { const n = document.createElementNS("http://www.w3.org/2000/svg", tag); for (const k in a) n.setAttribute(k, a[k]); if (text != null) n.textContent = text; return n; };
const fmt = d => Math.round(d).toLocaleString("en-AU");
const grade = () => st.dir === 0 ? 0 : st.dir * st.x;
const gradeText = g => g === 0 ? "level track" : `1 in ${Math.abs(g)} ${g > 0 ? "rising" : "falling"}`;
const adj = d => d * (1 + st.allow / 100);

// Linear in speed and in slope. Returns {d} or {why}.
function distance(name, v, g) {
  const c = C[name], i = slope(g), s = c.grades.map(slope); // s runs high to low
  const top = c.speeds[c.speeds.length - 1], low = c.speeds[0] > 10 ? c.speeds[0] : 0; // GB tables start too fast to join up to zero
  if (v > top) return { why: `table stops at ${fmt(top)} km/h` };
  if (i > s[0] + 1e-12 || i < s[s.length - 1] - 1e-12)
    return { why: c.grades.length === 1 ? "level track only" : `table stops at 1 in ${Math.abs(c.grades[0])}` };
  if (v < low) return { why: `table starts at ${fmt(low)} km/h` };
  const col = k => {
    let v0 = 0, d0 = 0;
    for (let r = 0; r < c.speeds.length; r++) {
      const v1 = c.speeds[r], d1 = c.d[r][k];
      if (v <= v1) return d0 + (d1 - d0) * (v - v0) / (v1 - v0);
      v0 = v1; d0 = d1;
    }
    return d0;
  };
  let k = s.findIndex(q => q <= i + 1e-12);
  if (Math.abs(s[k] - i) < 1e-12) return { d: col(k) };
  const f = (i - s[k]) / (s[k - 1] - s[k]);
  return { d: col(k) + f * (col(k - 1) - col(k)) };
}

function assignSlots() {
  for (const n in slot) if (!st.sel.includes(n)) delete slot[n];
  for (const n of st.sel) if (!(n in slot)) { const used = Object.values(slot); slot[n] = [1, 2, 3, 4, 5, 6].find(k => !used.includes(k)); }
}
const colour = n => `var(--s${slot[n]})`;

function strip() {
  const box = $("strip"), g = grade();
  const r = st.sel.map(n => { const q = distance(n, st.v, g); return { n, why: q.why, d: q.why ? null : adj(q.d) }; })
    .sort((a, b) => (a.d ?? 1e9) - (b.d ?? 1e9));
  const max = Math.max(1, ...r.map(q => q.d || 0));
  box.replaceChildren(...r.map(q => {
    const b = el("b", { textContent: q.why || fmt(q.d) + " m" }); if (q.why) b.className = "out";
    const track = el("div", { className: "track" });
    if (!q.why) { const bar = el("i"); bar.style.width = 100 * q.d / max + "%"; bar.style.background = colour(q.n); track.append(bar); }
    return el("div", { className: "train" }, el("div", { className: "lab" }, el("span", { textContent: q.n }), b), track);
  }));
  if (!r.length) box.append(el("p", { textContent: "Pick a curve below to see its braking distance." }));
  else box.append(el("div", { className: "scale" }, el("span", { textContent: r[0].d == null ? "" : fmt(max) + " m before" }),
    el("span", { textContent: `${st.v} km/h, ${gradeText(g)}${st.allow ? `, ${st.allow > 0 ? "+" : "−"}${Math.abs(st.allow)}%` : ""}` }), el("b", { textContent: "Stop" })));
}

function picker() {
  const groups = [["TfNSW passenger", n => C[n].source.startsWith("TfNSW") && C[n].type === "passenger"], ["TfNSW freight", n => C[n].source.startsWith("TfNSW") && C[n].type === "freight"],
    ["ARTC passenger", n => C[n].source.startsWith("ARTC") && C[n].type === "passenger"], ["ARTC freight", n => C[n].source.startsWith("ARTC") && C[n].type === "freight"], ["Great Britain, trains (level track)", n => C[n].type === "train"], ["Great Britain, signal spacing (level track)", n => C[n].type === "signal spacing"]];
  $("picker").replaceChildren(...groups.map(([t, f]) => el("div", {}, el("h3", { textContent: t }), el("div", { className: "chips" }, ...NAMES.filter(f).map(n => {
    const inp = el("input", { type: "checkbox", value: n }), sp = el("span", { textContent: n }), l = el("label", { className: "chip", title: C[n].desc }, inp, sp);
    inp.addEventListener("change", () => { st.sel = inp.checked ? [...st.sel, n] : st.sel.filter(m => m !== n); render(); });
    return l;
  })))));
}
function syncPicker() {
  const full = st.sel.length >= SLOTS;
  document.querySelectorAll(".chip input").forEach(i => { i.checked = st.sel.includes(i.value); i.disabled = full && !i.checked; i.parentNode.style.setProperty("--c", i.checked ? colour(i.value) : ""); });
  $("pickNote").textContent = full ? "Six selected. Remove one to add another." : "Pick up to six.";
}

// ---- chart: distance across, speed up, as in the printed standards
let tipSpeed = null;
function series() {
  if (st.view === "compare") return st.sel.map(n => ({ label: n, name: n, g: grade(), stroke: colour(n), w: 2 }));
  const gs = C[st.fam].grades, up = gs.filter(g => g > 0), dn = gs.filter(g => g < 0);
  const tone = (list, g, p) => `var(--${p}${1 + Math.min(2, Math.floor(3 * list.indexOf(g) / list.length))})`;
  return gs.map(g => ({ label: g === 0 ? "Level" : `1 in ${Math.abs(g)} ${g > 0 ? "rising" : "falling"}`, name: st.fam, g, w: g === 0 ? 3 : 1.5,
    stroke: g === 0 ? "var(--ink)" : g > 0 ? tone(up, g, "r") : tone(dn, g, "f") }));
}
function niceStep(max, n) { const r = max / n, p = 10 ** Math.floor(Math.log10(r)); return [1, 2, 5, 10].map(k => k * p).find(k => k >= r); }
function chart() {
  const box = $("chart"), S = series().filter(s => !distance(s.name, C[s.name].speeds.at(-1), s.g).why), W = box.clientWidth || 600, H = Math.round(Math.min(520, Math.max(340, W * .6)));
  const fam = st.view === "family", a = st.allow ? `, adjusted ${st.allow > 0 ? "+" : "−"}${Math.abs(st.allow)}%` : "";
  $("chartTitle").textContent = fam ? `${st.fam}: ${C[st.fam].desc}${a}` : `Selected curves on ${gradeText(grade())}${a}`;
  $("familyCurve").hidden = !fam;
  const leg = fam ? [["var(--r2)", "Rising (darker is steeper)"], ["var(--ink)", "Level"], ["var(--f2)", "Falling (darker is steeper)"]].filter((_, k) => C[st.fam].grades.length > 1 || k === 1) : S.map(s => [s.stroke, s.label]);
  if (fam && matchMedia("(prefers-color-scheme:dark)").matches) leg.forEach(l => l[1] = l[1].replace("darker", "brighter"));
  $("legend").replaceChildren(...leg.map(([c, t]) => { const k = el("i", { className: "key" }); k.style.background = c; return el("span", {}, k, t); }));
  box.replaceChildren();
  if (!S.length) { box.append(el("p", { className: "note", style: "padding:1rem", textContent: st.sel.length ? "None of the selected curves covers this grade." : "Pick a curve to draw it here." })); return; }
  S.forEach(s => { const sp = C[s.name].speeds; s.pts = [...(sp[0] > 10 ? [] : [[0, 0]]), ...sp.map(v => [adj(distance(s.name, v, s.g).d), v])]; s.end = s.pts[s.pts.length - 1]; });
  const dMax = Math.max(...S.map(s => s.end[0])), vMax = Math.ceil(Math.max(...S.map(s => s.end[1])) / 20) * 20;
  const step = niceStep(dMax, W < 500 ? 4 : 8), xMax = Math.ceil(dMax / step) * step, m = { l: 44, r: 18, t: 16, b: 46 };
  const X = d => m.l + d / xMax * (W - m.l - m.r), Y = v => H - m.b - v / vMax * (H - m.t - m.b);
  const g = svg("svg", { viewBox: `0 0 ${W} ${H}`, role: "img", tabindex: 0, "aria-label": $("chartTitle").textContent + ". Values are in the table below. Use the up and down arrow keys to read distances." });
  for (let d = 0; d <= xMax + 1e-6; d += step) { g.append(svg("line", { x1: X(d), x2: X(d), y1: m.t, y2: H - m.b, stroke: "var(--grid)" }), svg("text", { x: X(d), y: H - m.b + 17, "text-anchor": d + step > xMax ? "end" : "middle" }, fmt(d))); }
  for (let v = 0; v <= vMax; v += vMax > 200 ? 50 : 20) { g.append(svg("line", { x1: m.l, x2: W - m.r, y1: Y(v), y2: Y(v), stroke: v ? "var(--grid)" : "var(--steel)" }), svg("text", { x: m.l - 7, y: Y(v) + 4, "text-anchor": "end" }, v)); }
  g.append(svg("text", { x: (m.l + W - m.r) / 2, y: H - 8, "text-anchor": "middle" }, "Stopping distance (m)"), svg("text", { x: 12, y: (m.t + H - m.b) / 2, transform: `rotate(-90 12 ${(m.t + H - m.b) / 2})`, "text-anchor": "middle" }, "Speed (km/h)"));
  S.forEach(s => g.append(svg("path", { d: "M" + s.pts.map(p => X(p[0]).toFixed(1) + " " + Y(p[1]).toFixed(1)).join("L"), fill: "none", stroke: s.stroke, "stroke-width": s.w, "stroke-linejoin": "round", "stroke-linecap": "round" })));
  if (!fam && S.length <= 4) { // name lines at their ends where there is room
    const placed = [];
    [...S].sort((p, q) => Y(p.end[1]) - Y(q.end[1])).forEach(s => {
      const w = s.label.length * 7, x = Math.min(X(s.end[0]), W - m.r) - 6, y = Math.max(12, Y(s.end[1]) - 6);
      if (x - w < m.l || placed.some(p => Math.abs(p.y - y) < 14 && x - w < p.x && p.x - p.w < x)) return;
      placed.push({ x, y, w }); g.append(svg("text", { x, y, "text-anchor": "end", class: "name" }, s.label));
    });
  }
  const hair = svg("line", { x1: m.l, x2: W - m.r, stroke: "var(--ink2)", "stroke-dasharray": "3 3" }), dots = svg("g"), tip = el("div", { className: "tip" });
  g.append(hair, dots); box.append(g, tip);
  const cursor = v => {
    hair.setAttribute("y1", Y(v)); hair.setAttribute("y2", Y(v)); dots.replaceChildren();
    const R = S.map(s => ({ s, q: distance(s.name, v, s.g) })).filter(r => !r.q.why);
    R.forEach(r => dots.append(svg("circle", { cx: X(adj(r.q.d)), cy: Y(v), r: fam ? 3 : 4.5, fill: r.s.stroke, stroke: "var(--surface)", "stroke-width": 2 })));
    return R;
  };
  const show = v => {
    tipSpeed = v = Math.max(1, Math.min(vMax, Math.round(v))); hair.style.display = "";
    const R = cursor(v), pick = fam && R.length > 7 ? R.filter(r => [30, 33, 60, 100, 0].includes(Math.abs(r.s.g))) : R;
    tip.replaceChildren(el("strong", { textContent: v + " km/h" }), ...pick.map(r => { const k = el("i", { className: "key" }); k.style.background = r.s.stroke; return el("div", {}, k, el("b", { textContent: fmt(adj(r.q.d)) + " m" }), el("em", { textContent: r.s.label })); }));
    tip.hidden = false;
    const low = Y(v) > H / 2; // the free corner of the plot is bottom right, else top left
    tip.style.left = low ? m.l + 8 + "px" : "auto"; tip.style.right = low ? "auto" : m.r + 4 + "px";
    tip.style.top = low ? m.t + 4 + "px" : "auto"; tip.style.bottom = low ? "auto" : m.b + 6 + "px";
  };
  const hide = () => { tip.hidden = true; tipSpeed = null; const on = st.v <= vMax; hair.style.display = on ? "" : "none"; if (on) cursor(st.v); else dots.replaceChildren(); };
  const move = e => { const b = g.getBoundingClientRect(); show((H - m.b - (e.clientY - b.top) * H / b.height) / (H - m.t - m.b) * vMax); };
  g.addEventListener("pointermove", move); g.addEventListener("pointerdown", move); g.addEventListener("pointerleave", hide); g.addEventListener("blur", hide);
  g.addEventListener("focus", () => { if (g.matches(":focus-visible")) show(st.v); });
  g.addEventListener("keydown", e => { const k = { ArrowUp: 5, ArrowDown: -5 }[e.key]; if (k) { e.preventDefault(); show((tipSpeed ?? st.v) + k); } });
  hide();
}

function tableRows() {
  const g = grade(), top = Math.max(0, ...st.sel.map(n => Math.max(...C[n].speeds))), rows = [];
  for (let v = 10; v <= top; v += 10) rows.push([v, ...st.sel.map(n => { const q = distance(n, v, g); return q.why ? null : Math.round(adj(q.d)); })]);
  return rows;
}
function table() {
  const head = ["Speed (km/h)", ...st.sel], rows = tableRows();
  $("tableCap").textContent = `Metres on ${gradeText(grade())}${st.allow ? `, adjusted by ${st.allow}%` : ""}. A dash means the published table does not go that far.`;
  $("table").replaceChildren(el("thead", {}, el("tr", {}, ...head.map(h => el("th", { scope: "col", textContent: h })))),
    el("tbody", {}, ...rows.map(r => el("tr", {}, el("th", { scope: "row", textContent: r[0] }), ...r.slice(1).map(d => el("td", { textContent: d == null ? "–" : fmt(d) }))))));
}
$("csv").addEventListener("click", () => {
  const out = [["speed_kph", ...st.sel], ...tableRows().map(r => r.map(x => x ?? ""))].map(r => r.join(",")).join("\n");
  const a = el("a", { href: URL.createObjectURL(new Blob([out + "\n"], { type: "text/csv" })), download: `braking_${gradeText(grade()).replace(/ /g, "_")}.csv` });
  document.body.append(a); a.click(); a.remove(); setTimeout(() => URL.revokeObjectURL(a.href), 1000);
});

function equations() {
  const num = x => String(x).replace("-", "−").replace(/e−?-?(\d+)/, (_, p) => " × 10⁻" + [...p].map(k => "⁰¹²³⁴⁵⁶⁷⁸⁹"[k]).join(""));
  $("equations").replaceChildren(...NAMES.filter(n => C[n].eq).map(n => {
    const e = C[n].eq, L = [], knots = e.decel_speeds_kph && e.decel_speeds_kph.map((v, k) => `${v} km/h: ${e.decel_mps2[k]}`).join(", ");
    if (e.form === "closed") {
      L.push(`D = ${e.t_s ? e.t_s + " v + " : ""}v² ÷ 2${e.level_speeds_kph ? "a" : "(a + 9.8 i)"}`);
      if (e.decel_poly) L.push("a = " + e.decel_poly.map((c, k) => (k ? (c < 0 ? " − " : " + ") + num(Math.abs(c)) : num(c)) + ["", " V", " V²", " V³", " V⁴"][k]).join(""));
      else L.push(`a (m/s²), straight line between: ${knots}`);
    } else {
      L.push(`dv/dt = −(a × min(1, t ÷ ${e.build_up_s}) + 9.8 i), stepped from v to 0 to give distance s`, `D = ${e.allowance} s + ${e.end_term} ÷ (${e.decel_mps2[0]} + 9.8 i)`, `a (m/s²), straight line between: ${knots}`);
    }
    return el("details", {}, el("summary", {}, n, el("em", { textContent: e.level_speeds_kph ? `within ${e.error.from_30_kph_max_pct}%, level track, ${fmt(e.level_speeds_kph[0])} to ${fmt(e.level_speeds_kph[1])} km/h` : `within ${e.error.from_30_kph_max_pct}%, or ${Math.ceil(e.error.below_30_kph_max_m)} m under 30 km/h` })), el("div", { className: "eq" }, ...L.map(t => el("p", { textContent: t }))));
  }));
}

function save() { const p = new URLSearchParams({ v: st.v, g: grade(), a: st.allow, c: st.sel.join("|") }); try { history.replaceState(null, "", "#" + p); } catch { /* preview frames */ } }
function restore() {
  const p = new URLSearchParams(location.hash.slice(1)), n = (k, lo, hi) => { const x = parseFloat(p.get(k)); return p.has(k) && x >= lo && x <= hi ? x : null; };
  st.v = n("v", 5, V_MAX) ?? st.v; st.allow = n("a", -50, 100) ?? st.allow;
  const g = n("g", -1e5, 1e5); if (g != null && (g === 0 || Math.abs(g) >= 30)) { st.dir = Math.sign(g); if (g) st.x = Math.abs(g); }
  if (p.has("c")) st.sel = p.get("c").split("|").filter(c => c in C).slice(0, SLOTS);
}
function render() {
  assignSlots(); $("speedRange").max = Math.max(170, st.v, ...st.sel.map(n => Math.min(V_MAX, Math.floor(C[n].speeds.at(-1))))); $("speedRange").value = st.v; $("mph").textContent = st.sel.some(n => n.startsWith("GB")) ? `(${Math.round(st.v / 1.609344)} mile/h)` : ""; if (document.activeElement !== $("speed")) $("speed").value = st.v;
  if (document.activeElement !== $("x")) $("x").value = st.x; if (document.activeElement !== $("allow")) $("allow").value = st.allow;
  $("x").disabled = st.dir === 0; $("pct").textContent = st.dir === 0 ? "" : `(${(100 / st.x).toFixed(2)}%)`;
  document.querySelector(`[name=dir][value="${st.dir}"]`).checked = true; document.querySelector(`[name=view][value=${st.view}]`).checked = true; $("familyCurve").value = st.fam;
  strip(); syncPicker(); chart(); table(); save();
}
const bindNum = (id, key, lo, hi) => { $(id).addEventListener("input", () => { const x = parseFloat($(id).value); if (x >= lo && x <= hi) { st[key] = x; render(); } }); $(id).addEventListener("change", () => { let x = parseFloat($(id).value); if (isNaN(x)) x = st[key]; st[key] = Math.min(hi, Math.max(lo, x)); $(id).value = st[key]; render(); }); };
bindNum("speed", "v", 5, V_MAX); bindNum("x", "x", 30, 100000); bindNum("allow", "allow", -50, 100);
$("speedRange").addEventListener("input", e => { st.v = +e.target.value; $("speed").value = st.v; render(); });
document.querySelectorAll("[name=dir]").forEach(r => r.addEventListener("change", () => { st.dir = +r.value; render(); }));
document.querySelectorAll("[name=view]").forEach(r => r.addEventListener("change", () => { st.view = r.value; if (st.view === "family" && st.sel.length && !st.sel.includes(st.fam)) st.fam = st.sel[0]; render(); }));
$("familyCurve").append(...NAMES.map(n => el("option", { value: n, textContent: n })));
$("familyCurve").addEventListener("change", e => { st.fam = e.target.value; render(); });
$("controls").addEventListener("submit", e => e.preventDefault());
let rw = innerWidth; addEventListener("resize", () => { if (innerWidth !== rw) { rw = innerWidth; chart(); } });
matchMedia("(prefers-color-scheme:dark)").addEventListener("change", chart);
restore(); picker(); equations(); render();
document.fonts?.ready.then(chart);

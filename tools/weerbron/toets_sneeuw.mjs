// What a snow difference does to the probability: own HRES files, with only the snow depth taken
// from Open-Meteo's copy of the same run.
//   node tools/weerbron/toets_sneeuw.mjs 2027-01-02 [datadir]
import { readFileSync } from "node:fs";
import { fetchWeather, predict } from "../../js/engine.js";

const date = process.argv[2];
const dir = process.argv[3] || new URL("../../.weerbron/data", import.meta.url).pathname;
const { run, places } = JSON.parse(readFileSync(`${dir}/manifest.json`, "utf8"));
const url = "https://single-runs-api.open-meteo.com/v1/forecast?models=ecmwf_ifs&timezone=Europe%2FAmsterdam"
  + `&run=${run.slice(0, 16)}&forecast_days=15&hourly=snow_depth`
  + `&latitude=${places.map((p) => p.lat)}&longitude=${places.map((p) => p.lon)}`;
const res = await fetch(url);
if (!res.ok) throw new Error(`${res.status} ${await res.text()}`);
const om = await res.json();

const rows = [];
for (const [i, p] of places.entries()) {
  const file = JSON.parse(readFileSync(`${dir}/${p.name}/hres.json`, "utf8"));
  globalThis.fetch = async (u) => {
    const q = new URL(u).searchParams;
    const cut = (block) => {
      const keep = block.time.map((t) => t.slice(0, 10) >= q.get("start_date") && t.slice(0, 10) <= q.get("end_date"));
      return Object.fromEntries(Object.entries(block).map(([k, v]) => [k, v.filter((_, j) => keep[j])]));
    };
    return new Response(JSON.stringify({ daily: cut(file.daily), hourly: cut(file.hourly) }));
  };
  const w = await fetchWeather(p.lat, p.lon, date);
  const snow = om[i].hourly.snow_depth[om[i].hourly.time.indexOf(`${date}T10:00`)];
  if ((w.vorst.snow >= 0.01) === (snow >= 0.01)) continue;
  const swapped = { ...w, vorst: { ...w.vorst, snow } };
  const pct = (x, type) => Math.round(100 * predict(x, type).probability);
  rows.push({
    place: p.name, ownCm: +(100 * w.vorst.snow).toFixed(1), omCm: +(100 * snow).toFixed(1),
    gras: [pct(w, "natuurgras"), pct(swapped, "natuurgras")],
    kunst: [pct(w, "kunstgras"), pct(swapped, "kunstgras")],
  });
}
for (const r of rows) {
  console.log(`${r.place.padEnd(14)} snow cm ${r.ownCm} -> ${r.omCm}  gras ${r.gras.join(" -> ")}  kunst ${r.kunst.join(" -> ")}`);
}

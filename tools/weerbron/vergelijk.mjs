// Compare the engine's probabilities on Open-Meteo with those on the files built by bouw.py.
// Both sides run the unchanged js/engine.js; only fetch() is redirected.
//   node tools/weerbron/vergelijk.mjs [datadir] > .weerbron/vergelijk.json
import { createHash } from "node:crypto";
import { existsSync, mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { fetchWeather, fetchConsuls, predict } from "../../js/engine.js";

const dir = process.argv[2] || new URL("../../.weerbron/data", import.meta.url).pathname;
const manifest = JSON.parse(readFileSync(`${dir}/manifest.json`, "utf8"));
const net = globalThis.fetch;
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const cache = `${dir}/../openmeteo-cache`;
mkdirSync(cache, { recursive: true });

/** One Open-Meteo call, cached, waiting out the free tier's per-minute limit. */
async function openMeteo(url, opts) {
  const file = `${cache}/${createHash("sha1").update(url.href).digest("hex")}.json`;
  if (existsSync(file)) return new Response(readFileSync(file));
  // CACHE_ONLY=1 reports on what was already fetched, without touching the hourly limit.
  if (process.env.CACHE_ONLY) return new Response("", { status: 429 });
  for (let attempt = 0; ; attempt++) {
    await sleep(150);
    // The engine's 12 s abort signal is dropped: the wait below is longer than that.
    const res = await net(url, { ...opts, signal: undefined });
    if (res.status === 429 && attempt < 5) {
      process.stderr.write("rate limit, waiting 65 s\n");
      await sleep(65_000);
      continue;
    }
    const body = await res.text();
    if (res.ok) writeFileSync(file, body);
    return new Response(body, { status: res.status });
  }
}

/** Answer an engine request from a local file, cut to the requested days. */
function fromFile(url, file) {
  const q = new URL(url).searchParams;
  const inRange = (t) => t.slice(0, 10) >= q.get("start_date") && t.slice(0, 10) <= q.get("end_date");
  const cut = (block) => {
    const keep = block.time.map(inRange);
    return Object.fromEntries(Object.entries(block).map(([k, v]) => [k, v.filter((_, i) => keep[i])]));
  };
  return new Response(JSON.stringify({ daily: cut(file.daily), hourly: cut(file.hourly) }));
}

/** mode: "live" (Open-Meteo best match), "om-ecmwf" (Open-Meteo, ECMWF model only) or "eigen". */
function useSource(mode, place) {
  globalThis.fetch = async (url, opts) => {
    const u = new URL(url);
    if (mode === "eigen") {
      const file = u.hostname.startsWith("ensemble") ? "ens" : "hres";
      return fromFile(url, JSON.parse(readFileSync(`${dir}/${place}/${file}.json`, "utf8")));
    }
    if (mode === "om-ecmwf" && !u.hostname.startsWith("ensemble")) u.searchParams.set("models", "ecmwf_ifs");
    return openMeteo(u, opts);
  };
}

const round = (p) => Math.round(p * 1000) / 1000;
const median = (a) => [...a].sort((x, y) => x - y)[Math.floor(a.length / 2)];

async function measure(mode, p, date) {
  useSource(mode, p.name);
  const w = await fetchWeather(p.lat, p.lon, date);
  const out = {
    gras: round(predict(w, "natuurgras").probability),
    kunst: round(predict(w, "kunstgras").probability),
    weather: {
      temp: w.temperature, tmin: w.vorst.tmin, rain: w.precipitation, rain7d: w.precip_7d_sum,
      gust: w.wind_gusts, frost7d: w.frost_days_7d, soil0: w.vorst.soil0, soil1: w.vorst.soil1, snow: w.vorst.snow,
    },
    raw: w,
  };
  if (mode !== "om-ecmwf") {
    const votes = await fetchConsuls(p.lat, p.lon, date, w.series, "natuurgras", undefined, { detail: true });
    if (votes) {
      out.ens = {
        members: votes.length,
        mean: round(votes.reduce((s, v) => s + v.p, 0) / votes.length),
        median: round(median(votes.map((v) => v.p))),
        gust: median(votes.map((v) => v.gust)),
      };
    }
  }
  return out;
}

const rows = [];
for (const date of manifest.match_days) {
  for (const p of manifest.places) {
    const row = { place: p.name, date };
    for (const mode of ["live", "om-ecmwf", "eigen"]) {
      try {
        row[mode] = await measure(mode, p, date);
      } catch (err) {
        row[mode] = { error: err.message };
      }
    }
    // Same own weather with only the gusts taken from Open-Meteo's ECMWF: what the gust gap does.
    if (row.eigen.raw && row["om-ecmwf"].raw) {
      const swapped = { ...row.eigen.raw, wind_gusts: row["om-ecmwf"].raw.wind_gusts };
      row.eigen.grasOtherGust = round(predict(swapped, "natuurgras").probability);
    }
    for (const mode of ["live", "om-ecmwf", "eigen"]) delete row[mode].raw;
    rows.push(row);
  }
  process.stderr.write(`${date} done\n`);
}
globalThis.fetch = net;
console.log(JSON.stringify({ measured: new Date().toISOString(), run: manifest.run, rows }));

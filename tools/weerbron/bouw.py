#!/usr/bin/env python3
"""Build the model weather inputs from ECMWF open data (CC BY 4.0).

Writes, per place, hres.json and ens.json in the same shape as the Open-Meteo
responses that js/engine.js reads, so the engine can consume them unchanged.

    python3 -m venv .weerbron/venv
    .weerbron/venv/bin/pip install eccodes==2.51.0 numpy
    .weerbron/venv/bin/python tools/weerbron/bouw.py --datum 2027-01-02

Only the grid points of the requested places are kept; GRIB messages are
fetched with HTTP range requests and never written to disk.
"""
import argparse
import ast
import json
import math
import time
import urllib.error
import urllib.request
from concurrent.futures import ProcessPoolExecutor
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[2]
TZ = ZoneInfo("Europe/Amsterdam")
BRONNEN = {
    "google": "https://storage.googleapis.com/ecmwf-open-data",
    "aws": "https://ecmwf-forecasts.s3.eu-central-1.amazonaws.com",
    "ecmwf": "https://data.ecmwf.int/forecasts",
}
MEMBERS = 50  # perturbed; member 0 is the control run from the oper stream
VELDEN = ("2t", "tp", "10fg", "mn2t", "sot1", "sot2", "sd", "rsn")
KICKOFF_UREN = range(10, 15)
NAAMSVERMELDING = {
    "copyright": "This service is based on data and products of the European Centre for "
                 "Medium-Range Weather Forecasts (ECMWF)",
    "source": "www.ecmwf.int",
    "licence": "CC BY 4.0, https://creativecommons.org/licenses/by/4.0/",
    "disclaimer": "ECMWF does not accept any liability whatsoever for any error or omission in "
                  "the data, their availability, or for any loss or damage arising from their use.",
    "modified": "Point extraction from the grid and aggregation to local days",
}


def plaatsen_uit_site() -> list[dict]:
    """The place list of the site, read from tools/gen_pages.py without importing it."""
    tree = ast.parse((ROOT / "tools" / "gen_pages.py").read_text(encoding="utf-8"))
    for node in tree.body:
        target = getattr(node, "target", None) or (getattr(node, "targets", None) or [None])[0]
        if getattr(target, "id", "") == "PLAATSEN":
            return [{"name": n, "lat": lat, "lon": lon} for n, _, lat, lon in ast.literal_eval(node.value)]
    raise SystemExit("PLAATSEN not found in tools/gen_pages.py")


def lokaal(dag: date, uur: int = 0) -> datetime:
    """Local Amsterdam wall time as UTC."""
    return datetime(dag.year, dag.month, dag.day, uur, tzinfo=TZ).astimezone(timezone.utc)


def slots(run: datetime, eerste: date, laatste: date) -> list[tuple[datetime, datetime, int, int]]:
    """Time steps (end, run, step, hours) from the first to the last local day.

    Before `run` the steps 3..12 of the latest earlier 00/12z run are used, so
    history is always the shortest lead available at that spacing.
    """
    start, eind = lokaal(eerste), lokaal(laatste + timedelta(days=1))
    out = []
    t = datetime(start.year, start.month, start.day, tzinfo=timezone.utc)
    while t <= start:
        t += timedelta(hours=3)
    while t <= run:
        basis = t - timedelta(hours=3)
        basis = basis.replace(hour=basis.hour // 12 * 12)
        out.append((t, basis, int((t - basis).total_seconds() // 3600), 3))
        t += timedelta(hours=3)
    step = int((t - run).total_seconds() // 3600)
    while True:
        uren = 3 if step <= 144 else 6
        out.append((run + timedelta(hours=step), run, step, uren))
        # One hour of slack: the last step before local midnight is enough.
        if run + timedelta(hours=step) >= eind - timedelta(hours=1):
            return out
        step += 3 if step < 144 else 6


def stoot_param(aanwezig: set[str]) -> str | None:
    """Gusts are published as 10fg (up to 90 h and beyond 144 h) or 10fg3 (in between)."""
    return next((p for p in ("10fg", "10fg3") if p in aanwezig), None)


def veld_van(entry: dict, stoot: str | None) -> str | None:
    """Map an index line to one of VELDEN, or None if the model does not need it."""
    p = entry["param"]
    if p in ("2t", "tp", "sd", "rsn"):
        return p
    if p == "sot" and entry.get("levelist") in ("1", "2"):
        return "sot" + entry["levelist"]
    if p in ("mn2t3", "mn2t6"):
        return "mn2t"
    return "10fg" if p == stoot else None


def haal(url: str, bereik: tuple[int, int] | None = None) -> bytes:
    req = urllib.request.Request(url)
    if bereik:
        req.add_header("Range", f"bytes={bereik[0]}-{bereik[0] + bereik[1] - 1}")
    for poging in range(8):
        try:
            with urllib.request.urlopen(req, timeout=60) as resp:
                return resp.read()
        except urllib.error.HTTPError as e:
            if e.code not in (429, 500, 502, 503, 504) or poging == 7:
                raise
        except (urllib.error.URLError, TimeoutError, ConnectionError):
            if poging == 7:
                raise
        time.sleep(min(2 ** poging, 30))
    raise AssertionError("unreachable")


def bestand(basis: str, run: datetime, step: int, stream: str, res: str) -> str:
    stamp = run.strftime("%Y%m%d%H%M%S")
    soort = "enfo-ef" if stream == "enfo" else "oper-fc"
    # From 20 October 2026 the 0.1 degree files are split into surface and pressure levels.
    sfc = "-sfc" if res == "0p1" else ""
    return f"{basis}/{run:%Y%m%d}/{run:%H}z/ifs/{res}/{stream}/{stamp}-{step}h-{soort}{sfc}"


def decodeer(job: tuple) -> tuple:
    """Fetch one GRIB message and return the values at the wanted grid points."""
    import eccodes as ec

    url, bereik, sleutel, punten = job
    h = ec.codes_new_from_message(haal(url, bereik))
    try:
        waarden = ec.codes_get_values(h)
        start, _, stop = str(ec.codes_get(h, "stepRange")).partition("-")
        return (sleutel, [float(waarden[i]) for i in punten],
                int(stop or start) - int(start), str(ec.codes_get(h, "units")))
    finally:
        ec.codes_release(h)


def roosterpunten(url: str, entry: dict, plaatsen: list[dict]) -> list[int]:
    """Nearest land point (of the four surrounding ones) for every place."""
    import eccodes as ec

    h = ec.codes_new_from_message(haal(url, (entry["_offset"], entry["_length"])))
    try:
        ni, nj = ec.codes_get(h, "Ni"), ec.codes_get(h, "Nj")
        lat0 = ec.codes_get(h, "latitudeOfFirstGridPointInDegrees")
        lon0 = ec.codes_get(h, "longitudeOfFirstGridPointInDegrees")
        d = ec.codes_get(h, "iDirectionIncrementInDegrees")
        if ec.codes_get(h, "jScansPositively") or ec.codes_get(h, "iScansNegatively"):
            raise SystemExit("unexpected grid scan order")
        land = ec.codes_get_values(h)
    finally:
        ec.codes_release(h)
    out = []
    for p in plaatsen:
        rij, kol = (lat0 - p["lat"]) / d, ((p["lon"] - lon0) % 360) / d
        buren = [(j, i) for j in (math.floor(rij), math.ceil(rij)) for i in (math.floor(kol), math.ceil(kol))]
        afstand = {
            j * ni + i % ni: math.hypot(j - rij, (i - kol) * math.cos(math.radians(p["lat"])))
            for j, i in buren if 0 <= j < nj
        }
        op_land = [k for k in afstand if land[k] >= 0.5]
        out.append(min(op_land or afstand, key=afstand.get))
    return out


def interpoleer(t: float, xs: list[float], ys: list[float]) -> float:
    if t <= xs[0]:
        return ys[0]
    for i in range(1, len(xs)):
        if t <= xs[i]:
            f = (t - xs[i - 1]) / (xs[i] - xs[i - 1])
            return ys[i - 1] + f * (ys[i] - ys[i - 1])
    return ys[-1]


def dagwaarden(reeks: list[dict], dagen: list[date], vanaf: date) -> tuple[dict, dict]:
    """Aggregate one member at one place into Open-Meteo shaped daily and hourly blocks.

    `reeks` is ordered in time; each item has end (unix s), hours and the VELDEN
    (None when missing). Days before `vanaf` stay null.
    """
    daily = {k: [] for k in ("temperature_2m_mean", "temperature_2m_min",
                             "precipitation_sum", "wind_gusts_10m_max")}
    hourly = {k: [] for k in ("time", "soil_temperature_0_to_7cm",
                              "soil_temperature_7_to_28cm", "snow_depth")}
    ends = [s["end"] for s in reeks]

    def op_uur(veld: str, t: float) -> float | None:
        # Only interpolate between known neighbours; a gap stays a gap.
        ys = [s[veld] for s in reeks]
        links = max((i for i, x in enumerate(ends) if x <= t), default=0)
        rechts = min((i for i, x in enumerate(ends) if x >= t), default=len(ends) - 1)
        if ys[links] is None or ys[rechts] is None:
            return None
        return interpoleer(t, ends[links:rechts + 1], [ys[links], ys[rechts]][:rechts - links + 1])

    # Cumulative precipitation in metres, starting at the beginning of the first step.
    cum_t = [ends[0] - reeks[0]["hours"] * 3600] + ends
    cum = [0.0]
    for s in reeks:
        cum.append(cum[-1] + (s["tp"] if s["tp"] is not None else math.nan))

    for dag in dagen:
        start, eind = lokaal(dag).timestamp(), lokaal(dag + timedelta(days=1)).timestamp()
        leeg = dag < vanaf
        temps = [] if leeg else [op_uur("2t", start + u * 3600) for u in range(int((eind - start) // 3600))]
        binnen = [] if leeg else [s for s in reeks if start <= s["end"] - s["hours"] * 1800 < eind]

        def alle(veld: str) -> list[float] | None:
            vals = [s[veld] for s in binnen]
            return vals if vals and None not in vals else None

        mins, stoten = alle("mn2t"), alle("10fg")
        daily["temperature_2m_mean"].append(
            round(sum(temps) / len(temps) - 273.15, 2) if temps and None not in temps else None)
        daily["temperature_2m_min"].append(round(min(mins) - 273.15, 2) if mins else None)
        daily["wind_gusts_10m_max"].append(round(max(stoten) * 3.6, 1) if stoten else None)
        regen = math.nan if leeg else (interpoleer(eind, cum_t, cum) - interpoleer(start, cum_t, cum)) * 1000
        daily["precipitation_sum"].append(None if math.isnan(regen) else round(max(0.0, regen), 2))

        for uur in KICKOFF_UREN:
            t = lokaal(dag, uur).timestamp()
            s0, s1, sd, rsn = (None if leeg else op_uur(v, t) for v in ("sot1", "sot2", "sd", "rsn"))
            hourly["time"].append(f"{dag.isoformat()}T{uur:02d}:00")
            hourly["soil_temperature_0_to_7cm"].append(None if s0 is None else round(s0 - 273.15, 2))
            hourly["soil_temperature_7_to_28cm"].append(None if s1 is None else round(s1 - 273.15, 2))
            # sd is water equivalent; depth follows from the snow density.
            hourly["snow_depth"].append(None if sd is None or not rsn else round(max(0.0, sd) * 1000 / rsn, 3))
    daily["time"] = [d.isoformat() for d in dagen]
    return daily, hourly


def samenvoegen(blokken: list[tuple[dict, dict]]) -> dict:
    """Open-Meteo ensemble shape: member 0 unsuffixed, the rest `_memberNN`."""
    uit = {"daily": {"time": blokken[0][0]["time"]}, "hourly": {"time": blokken[0][1]["time"]}}
    for m, (daily, hourly) in enumerate(blokken):
        suffix = f"_member{m:02d}" if m else ""
        for soort, blok in (("daily", daily), ("hourly", hourly)):
            uit[soort].update({k + suffix: v for k, v in blok.items() if k != "time"})
    return uit


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--datum", action="append", required=True, type=date.fromisoformat,
                    help="match day YYYY-MM-DD; repeat for more days")
    ap.add_argument("--run", type=date.fromisoformat, help="date of the 00z run (default: today UTC)")
    ap.add_argument("--bron", choices=BRONNEN, default="google")
    ap.add_argument("--hres-res", choices=("0p1", "0p25"), default="0p1")
    ap.add_argument("--plaatsen", type=Path, help="JSON list of {name, lat, lon}; default: the site's places")
    ap.add_argument("--geen-ens", action="store_true", help="HRES only")
    ap.add_argument("--uit", type=Path, default=ROOT / ".weerbron" / "data")
    ap.add_argument("--jobs", type=int, default=12)
    args = ap.parse_args()

    run_dag = args.run or datetime.now(timezone.utc).date()
    run = datetime(run_dag.year, run_dag.month, run_dag.day, tzinfo=timezone.utc)
    if min(args.datum) < run_dag:
        ap.error("match days before the run date are not supported; pass an earlier --run")
    if max(args.datum) > run_dag + timedelta(days=14):
        ap.error("match day too far ahead for a 00z run (15 days of steps)")
    plaatsen = json.loads(args.plaatsen.read_text()) if args.plaatsen else plaatsen_uit_site()
    eerste, laatste = min(args.datum) - timedelta(days=7), max(args.datum)
    dagen = [eerste + timedelta(days=i) for i in range((laatste - eerste).days + 1)]
    basis = BRONNEN[args.bron]

    # HRES covers history plus forecast; the ensemble only from the run onwards.
    hres_slots = slots(run, eerste, laatste)
    ens_slots = [] if args.geen_ens else [s for s in hres_slots if s[1] == run and s[0] > run]
    # Control run and members on the same 0.25 degree grid.
    groepen = [("hres", "oper", args.hres_res, hres_slots, [0])]
    if ens_slots:
        groepen += [("ctl", "oper", "0p25", ens_slots, [0]),
                    ("ens", "enfo", "0p25", ens_slots, list(range(1, MEMBERS + 1)))]

    ontbreekt, punten, waarden, dekking, bytes_totaal = [], {}, {}, {}, 0
    with ProcessPoolExecutor(args.jobs) as pool:
        for groep, stream, res, lijst, leden in groepen:
            if res not in punten:
                url = bestand(basis, run, 0, "oper", res)
                lsm = next(e for e in map(json.loads, haal(url + ".index").decode().splitlines()) if e["param"] == "lsm")
                punten[res] = roosterpunten(url + ".grib2", lsm, plaatsen)
            # tp accumulates from step 0, so the step before each block is needed too.
            stappen = {}
            for _, r, step, uren in lijst:
                stappen[(r, step)] = set(VELDEN)
                if step - uren > 0:
                    stappen.setdefault((r, step - (3 if step <= 144 else 6)), {"tp"})
            jobs = []
            for (r, step), velden in sorted(stappen.items()):
                url = bestand(basis, r, step, stream, res)
                index = [json.loads(line) for line in haal(url + ".index").decode().splitlines()]
                stoot = stoot_param({e["param"] for e in index})
                gevonden = set()
                for e in index:
                    veld = veld_van(e, stoot)
                    lid = int(e.get("number", 0))
                    if veld in velden and lid in leden:
                        jobs.append((url + ".grib2", (e["_offset"], e["_length"]),
                                     (groep, r, step, lid, veld), punten[res]))
                        gevonden.add((veld, lid))
                        bytes_totaal += e["_length"]
                ontbreekt += [{"veld": v, "lid": m, "bron": url + ".index"}
                              for v in sorted(velden) for m in leden if (v, m) not in gevonden]
            print(f"{groep}: {len(jobs)} GRIB messages, {bytes_totaal / 1e9:.1f} GB total so far", flush=True)
            for n, (sleutel, vals, uren, eenheid) in enumerate(pool.map(decodeer, jobs, chunksize=4), 1):
                waarden[sleutel] = vals
                if sleutel[4] == "10fg":
                    dekking[sleutel[2]] = uren
                if sleutel[4] == "sd" and eenheid != "m of water equivalent":
                    raise SystemExit(f"unexpected unit for sd: {eenheid}")
                if n % 1000 == 0:
                    print(f"  {n}/{len(jobs)}", flush=True)

    def reeks(groep: str, lijst: list, lid: int, plek: int) -> list[dict]:
        uit = []
        for eind, r, step, uren in lijst:
            item = {"end": eind.timestamp(), "hours": uren}
            for veld in VELDEN:
                v = waarden.get((groep, r, step, lid, veld))
                item[veld] = None if v is None else v[plek]
            vorige = step - (3 if step <= 144 else 6)
            if item["tp"] is not None and vorige > 0:
                p = waarden.get((groep, r, vorige, lid, "tp"))
                item["tp"] = None if p is None else item["tp"] - p[plek]
            uit.append(item)
        return uit

    meta = {"run": run.isoformat(), "bron": basis, "attribution": NAAMSVERMELDING}
    for plek, p in enumerate(plaatsen):
        d = args.uit / p["name"]
        d.mkdir(parents=True, exist_ok=True)
        daily, hourly = dagwaarden(reeks("hres", hres_slots, 0, plek), dagen, eerste)
        (d / "hres.json").write_text(json.dumps({**meta, **p, "daily": daily, "hourly": hourly}))
        if ens_slots:
            blokken = [dagwaarden(reeks("ctl" if m == 0 else "ens", ens_slots, m, plek), dagen, run_dag)
                       for m in range(MEMBERS + 1)]
            (d / "ens.json").write_text(json.dumps({**meta, **p, **samenvoegen(blokken)}))

    manifest = {
        **meta, "match_days": [d.isoformat() for d in sorted(args.datum)],
        "hres_resolution": args.hres_res, "ens_resolution": "0p25", "members": 0 if args.geen_ens else MEMBERS + 1,
        "bytes": bytes_totaal, "places": plaatsen, "missing": ontbreekt,
        # Hours of each 3 or 6 hour step that the published gust maximum covers.
        "gust_hours_per_step": {str(k): v for k, v in sorted(dekking.items())},
    }
    (args.uit / "manifest.json").write_text(json.dumps(manifest, indent=1))
    print(f"wrote {len(plaatsen)} places to {args.uit}; missing fields: {len(ontbreekt)}")


if __name__ == "__main__":
    main()

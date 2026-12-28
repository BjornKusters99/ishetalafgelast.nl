#!/usr/bin/env python3
"""Check the conversion in bouw.py against Open-Meteo's copy of the very same HRES run.

    python3 tools/weerbron/toets_run.py [datadir]

Uses single-runs-api.open-meteo.com (ecmwf_ifs), so differences in run time drop out.
Only forecast days after the run day are compared.
"""
import json
import statistics
import sys
import urllib.request
from pathlib import Path

data = Path(sys.argv[1] if len(sys.argv) > 1 else Path(__file__).resolve().parents[2] / ".weerbron" / "data")
manifest = json.loads((data / "manifest.json").read_text())
places = manifest["places"]
url = (
    "https://single-runs-api.open-meteo.com/v1/forecast?models=ecmwf_ifs&timezone=Europe%2FAmsterdam"
    f"&run={manifest['run'][:16]}&forecast_days=7"
    "&hourly=temperature_2m,precipitation,wind_gusts_10m,soil_temperature_0_to_7cm,snow_depth"
    "&latitude=" + ",".join(str(p["lat"]) for p in places)
    + "&longitude=" + ",".join(str(p["lon"]) for p in places)
)
with urllib.request.urlopen(url, timeout=120) as resp:
    answers = json.load(resp)

diffs, snow_days, per_day = {}, {}, {}
for place, om in zip(places, answers):
    own = json.loads((data / place["name"] / "hres.json").read_text())
    h = om["hourly"]
    for i, day in enumerate(own["daily"]["time"]):
        if day <= manifest["run"][:10]:
            continue
        hours = [j for j, t in enumerate(h["time"]) if t.startswith(day)]
        values = {k: [h[k][j] for j in hours] for k in h if k != "time"}
        if len(hours) != 24 or any(None in v for v in values.values()):
            continue
        kickoff = [j for j, t in enumerate(own["hourly"]["time"]) if t.startswith(day)]
        theirs = {
            "temperature_2m_mean": statistics.mean(values["temperature_2m"]),
            "temperature_2m_min": min(values["temperature_2m"]),
            "precipitation_sum": sum(values["precipitation"]),
            "wind_gusts_10m_max": max(values["wind_gusts_10m"]),
            "soil_0_7_kickoff": min(values["soil_temperature_0_to_7cm"][10:15]),
            "snow_cm_10h": values["snow_depth"][10] * 100,
        }
        mine = {k: own["daily"][k][i] for k in theirs if k in own["daily"]}
        mine["soil_0_7_kickoff"] = min(own["hourly"]["soil_temperature_0_to_7cm"][j] for j in kickoff)
        mine["snow_cm_10h"] = own["hourly"]["snow_depth"][kickoff[0]] * 100
        snow = theirs["snow_cm_10h"] >= 1, mine["snow_cm_10h"] >= 1
        counts = snow_days.setdefault(day, [0, 0, 0])
        counts[0] += snow[0]
        counts[1] += snow[1]
        counts[2] += snow[0] != snow[1]
        for k in theirs:
            if mine[k] is not None:
                diffs.setdefault(k, []).append(mine[k] - theirs[k])
                if k in ("wind_gusts_10m_max", "precipitation_sum"):
                    per_day.setdefault((k, day), []).append(mine[k] - theirs[k])

print(f"own minus Open-Meteo, run {manifest['run'][:16]}, {len(places)} places")
for k, d in diffs.items():
    print(f"{k:22} n={len(d):4} mean={statistics.mean(d):+.2f} "
          f"mean abs={statistics.mean(map(abs, d)):.2f} max={max(d, key=abs):+.2f}")
for (k, day), d in sorted(per_day.items()):
    print(f"{day} {k:20} mean={statistics.mean(d):+.2f} max={max(d, key=abs):+.2f}")
for day, (om_n, own_n, differ) in snow_days.items():
    print(f"{day} places with snow cover >= 1 cm at 10h: Open-Meteo {om_n}, own {own_n}, disagree {differ}")

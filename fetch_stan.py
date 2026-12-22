"""Read the public STAN-5 feed. Python 3.10+, no dependencies."""
import argparse
import hashlib
import json
import math
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

URL = "https://raw.githubusercontent.com/Jsoo526/stan-corrections/data/latest.json"
FIELDS = ("phase_s", "A_sin_m", "A_cos_m", "C_sin_m", "C_cos_m")

def epoch(value):
    if not value.endswith("Z"):
        raise ValueError("UTC timestamp required")
    return datetime.fromisoformat(value[:-1]+"+00:00").timestamp()

def require(ok, reason):
    if not ok:
        raise ValueError(reason)

def finite(x):
    return type(x) in (float,int) and math.isfinite(x)

def validate(packet, now=None, tle=None):
    """Reject incompatible, stale or malformed packets. TLE is a local file path."""
    now = time.time() if now is None else now
    h, m, s = packet["header"], packet["model"], packet["station"]
    rows, orbit = packet["satellites"], packet["orbit"]
    require((h["format"],h["version"],h["status"],h["time_scale"]) ==
            ("STAN-5","1.0","READY","UTC"), "unknown format or status")
    cutoff, issued, end = (epoch(h[k]) for k in ("cutoff_utc","generated_utc","valid_until_utc"))
    require(h["update_interval_s"]==60 and h["window_s"]==7200 and h["sequence"]*60==cutoff
            and epoch(h["window_start_utc"])==cutoff-7200, "invalid time window")
    require(cutoff<=issued<cutoff+60 and issued<=now<end==cutoff+120, "expired or future packet")
    require(s["ref_locked"] is True and s["id"]=="STAN01" and s["datum"]=="WGS84"
            and len(s["ecef_m"])==3 and all(map(finite,s["ecef_m"])), "invalid reference station")
    require(tuple(m["fields"])==FIELDS and m["units"]==["s","m","m","m","m"] and
            m["name"]=="phase_ac_h1" and m["observation"]=="TL FOA" and finite(m["phase_s"])
            and abs(m["phase_s"])<=.5 and finite(m["phase_std_s"]) and m["phase_std_s"]>=0,
            "invalid correction model")
    require(orbit["frame"]=="ECEF" and orbit["propagator"]=="SGP4"
            and 0 < cutoff-epoch(orbit["received_utc"]) <= 86400
            and len(orbit["sha256"])==64 and len(bytes.fromhex(orbit["sha256"]))==32, "invalid orbit")
    if tle is not None:
        require(hashlib.sha256(Path(tle).read_bytes()).hexdigest()==orbit["sha256"], "SupGP mismatch")
    require(0<cutoff-epoch(packet["quality"]["last_observation_utc"])<=60, "old input")
    require(0<len(rows)==h["satellite_count"]==len({r["norad_id"] for r in rows}), "invalid satellite set")
    for r in rows:
        require(type(r["norad_id"]) is int and r["norad_id"]>0 and r["foa_count"]>=5
                and cutoff-7200<=epoch(r["last_observation_utc"])<cutoff
                and all(finite(r[k]) and abs(r[k])<=5000 for k in FIELDS[1:]), "invalid satellite row")
    return packet

def fetch(tle=None):
    req = urllib.request.Request(f"{URL}?t={time.time_ns()}",headers={"Cache-Control":"no-cache"})
    with urllib.request.urlopen(req,timeout=10) as response:
        payload = json.loads(response.read(1_000_000))
    return validate(payload,tle=tle)

def station_model(packet, tle, measurement_utc, received_utc):
    """Convert to station_fit.apply_packet input. Both timestamps are Unix seconds."""
    validate(packet,now=measurement_utc,tle=tle)
    require(epoch(packet["header"]["generated_utc"])<=received_utc<=measurement_utc,
            "packet was not available for this observation")
    desc = [{"kind":"phase","satellite_id":-1}]
    coefficients = [packet["model"]["phase_s"]]
    for row in packet["satellites"]:
        for key in FIELDS[1:]:
            desc.append({"kind":key[:-2],"satellite_id":row["norad_id"]})
            coefficients.append(row[key])
    # phase_ac_h1 has no time-polynomial terms. Use cutoff-relative feature times.
    return dict(status="READY",cutoff_s=0.,geometry_coefficients=coefficients,
                geometry_descriptors=desc,trained_satellites=[r["norad_id"] for r in packet["satellites"]])

if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tle",type=Path,help="verify a local SupGP TLE file before returning the packet")
    parser.add_argument("--watch",action="store_true",help="poll every 60 s, skip duplicate sequences")
    opts = parser.parse_args()
    previous = -1
    while True:
        try:
            data = fetch(opts.tle)
            seq = data["header"]["sequence"]
            if seq>previous:
                print(json.dumps(data,allow_nan=False),flush=True)
                previous = seq
        except (ValueError,KeyError,TypeError,OSError) as exc:
            if not opts.watch:
                raise SystemExit(f"STAN unavailable: {exc}")
            import sys
            print(datetime.now(timezone.utc),exc,file=sys.stderr,flush=True)
        if not opts.watch:
            break
        time.sleep(60)

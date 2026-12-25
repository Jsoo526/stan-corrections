"""STAN public receiver, Python 3.10+. Use UTC half-minute pairs with a legacy minute mode."""
import argparse
import hashlib
import json
import math
import os
import re
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

BASE = "https://raw.githubusercontent.com/Jsoo526/stan-corrections/data/"
HEADER = 67  # b"# " + SHA-256 hex + LF
MAX_AGE = 120

def minute_path(slot):
    return datetime.fromtimestamp(slot, timezone.utc).strftime("utc/%Y%m%d/%H/%M")

def slot_path(slot):
    return minute_path(slot) + ("-30" if slot % 60 == 30 else "")

def epoch(p):
    return datetime.strptime(p["utc"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc).timestamp()

def require(ok, reason):
    if not ok:
        raise ValueError(reason)

def bounded(x, limit):
    return type(x) in (int,float) and math.isfinite(x) and abs(x) <= limit

def validate(p, slot, now):
    require(isinstance(p,dict) and set(p)=={"utc","phase_s","sat"}, "invalid format")
    issued = epoch(p)
    require(slot <= issued < slot+60 and 0 <= now-issued < MAX_AGE, "old or future correction")
    require(bounded(p["phase_s"],.5) and isinstance(p["sat"],dict) and p["sat"], "invalid phase/sat")
    for norad,coefs in p["sat"].items():
        require(re.fullmatch(r"[1-9][0-9]{0,8}",norad) and isinstance(coefs,list) and
                len(coefs)==4 and all(bounded(v,5000) for v in coefs), "invalid correction row")
    return p

def version(head):
    require(re.fullmatch(rb"# [0-9a-f]{64}\n",head), "invalid TLE header")
    return head[2:66].decode("ascii")

def read(path, part=None):
    headers = {"Accept-Encoding":"identity"}
    if part is not None:
        headers["Range"] = "bytes="+part
    try:
        with urllib.request.urlopen(urllib.request.Request(BASE+path,headers=headers),timeout=8) as r:
            data = r.read(1_000_001)
            require(len(data)<=1_000_000, "response too large")
            if part and r.status==206:
                start=part.split("-")[0]
                require(r.headers.get("Content-Range","").startswith("bytes "+start+"-"),"wrong range")
            return data
    except urllib.error.HTTPError as exc:
        if exc.code==404:
            raise FileNotFoundError(path) from None
        raise

def replace_file(path, raw):
    path.parent.mkdir(parents=True,exist_ok=True)
    temp=path.with_suffix(f".{os.getpid()}.tmp")
    temp.write_bytes(raw)
    os.replace(temp,path)

def load_tle(path, cache, get=read):
    # Servers without byte range support may return the entire file with HTTP 200.
    prefix = get(path,"0-66")
    digest = version(prefix[:HEADER])
    target = Path(cache)/(digest+".tle")
    if target.is_file() and hashlib.sha256(target.read_bytes()).hexdigest()==digest:
        return target
    if len(prefix)>HEADER:
        raw = prefix[HEADER:]
    else:
        raw = get(path,"67-")
        if raw.startswith(b"# "):
            require(version(raw[:HEADER])==digest, "TLE changed during download")
            raw=raw[HEADER:]
    require(raw and hashlib.sha256(raw).hexdigest()==digest, "TLE hash mismatch")
    replace_file(target,raw)
    return target

class Receiver:
    def __init__(self, folder="stan_cache", *, corrections_only=False, get=read, clock=time.time, interval=30):
        require(interval in (30,60), "interval must be 30 or 60")
        self.interval = interval
        self.folder = Path(folder)
        self.state = self.folder/("corrections.json" if corrections_only else "current.json")
        self.get, self.clock, self.only = get,clock,corrections_only
        self.previous = -1
        if self.state.is_file():
            try:
                local=json.loads(self.state.read_bytes())
                last=epoch(local["correction"])
                validate(local["correction"],int(last)//60*60,self.clock())
                if not self.only:
                    name=local["tle"]
                    require(re.fullmatch(r"[0-9a-f]{64}\.tle",name),"invalid cache")
                    require(hashlib.sha256((self.folder/name).read_bytes()).hexdigest()==name[:-4],"corrupt TLE")
                self.previous=last
            except (OSError, ValueError, KeyError, TypeError):
                pass

    def poll(self):
        """Return (correction, matching TLE path) for a new packet, or None on no change."""
        now=self.clock()
        slot=int(now)//self.interval*self.interval
        # Leave a short publication margin before requesting a new immutable URL.
        if now-slot<15:
            slot-=self.interval
        for current in range(slot,slot-91,-self.interval):
            if self.previous>=current:
                return None
            name=slot_path(current)
            try:
                raw=self.get(name+".json")
            except FileNotFoundError:
                continue
            p=validate(json.loads(raw),current,self.clock())
            if epoch(p)<=self.previous:
                return None
            # Only after a new correction has arrived, check the two-line elements.
            tle=None if self.only else load_tle(name+".tle",self.folder,self.get)
            validate(p,current,self.clock())
            state={"correction":p,"tle":tle.name if tle else None}
            replace_file(self.state,json.dumps(state,separators=(",",":")).encode())
            self.previous=epoch(p)
            return p,tle
        return None

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--watch",action="store_true")
    parser.add_argument("--corrections-only",action="store_true")
    parser.add_argument("--folder",default="stan_cache")
    parser.add_argument("--interval",type=int,choices=(30,60),default=30)
    args=parser.parse_args()
    receiver=Receiver(args.folder,corrections_only=args.corrections_only,interval=args.interval)
    while True:
        try:
            result=receiver.poll()
            if result:
                print(json.dumps(result[0],separators=(",",":")),flush=True)
        except (OSError,ValueError,KeyError,TypeError) as exc:
            print(exc,file=sys.stderr,flush=True)
            if not args.watch:
                sys.exit(1)
        if not args.watch:
            break
        now=time.time()
        # Check each UTC slot after the publication margin.
        delay=(20-now%args.interval)%args.interval
        if args.interval==60 and receiver.previous < int(now)//60*60 and 20<=now%60<45:
            delay=45-now%60
        time.sleep(max(.2,delay))

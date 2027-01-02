#!/usr/bin/env python3
"""server.py [--demo] [--host ADDRESS] [--port N]: the observatory in one command. Receives with an ESP32-C6 or ESP32-S3 and shows it on http://127.0.0.1:8080/

--demo needs no hardware, no compiler, no NumPy and no network: it replays the records that the live receiver made from synthetic signals (samples/demo_feed.jsonl) under an invented sky.
/kiosk is the same for a screen on the wall, /tv is a 10-foot living-room view, /api/frame.png, /api/frame.jpg and /api/frame.bmp are single pictures (frame_render.py), and /api/stream.mjpeg is a live MJPEG stream. /api/export/ has the towers and the satellite passes as CSV and JSON (survey.py).
The page can ask for a band, pause, aim at one signal (aim.py), and choose how the frames look. There is no request that transmits, because there is nothing behind this server that could.
Nothing about this station leaves the computer unless you switch it on. Three things can use the network: orbital elements from CelesTrak in live mode; a collector if you name one (AGGREGATOR_URL, NETWORK_VIEW_URL; empty by default);
and ListenToSpace.com with --share-listentospace-public or SHARE_LISTENTOSPACE_PUBLIC=1, which makes counts and decoded satellites public (docs/JOIN_LISTENTOSPACE.md); --preview-listentospace-public shows what that would be and sends nothing.
One other web page can be allowed to read this station in your browser (ALLOW_WEB_ORIGIN, --allow-listentospace; nobody by default). It cannot give orders, and like everybody who sees a picture it gets the sky of the middle of your area, not that of your antenna (guests.py).
The page has no login and shows where your antenna is. --host 0.0.0.0 shows it to your whole local network; never put it on the internet. Pure standard library, live mode also pyserial.
Copyright (C) 2026 Keven Crick. SPDX-License-Identifier: GPL-3.0-only"""
import sys
if sys.version_info < (3, 11): sys.exit("The observatory needs Python 3.11 or newer, and this one is %d.%d. On a Mac, 'brew install python' brings a newer one. Is there a folder .venv already? Delete it and make it again, because it keeps the Python that made it" % sys.version_info[:2])
import argparse, collections, datetime, errno, functools, gzip, hashlib, http.client, ipaddress, json, math, os, pathlib, re, select, signal, socket, threading, time, urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
HERE = pathlib.Path(__file__).resolve().parent; sys.path[:0] = [str(HERE), str(HERE.parent / "decoders"), str(HERE.parent / "positioning")]
import aim, attribution, compare, demo_constellation, evidence, federation, frame_render, gnss_pipe, guests, member_sender, receiver, records, settings, sgp4_passes as P, spacecraft, survey      # noqa: E402
TYPES = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8", ".css": "text/css; charset=utf-8", ".svg": "image/svg+xml", ".webmanifest": "application/manifest+json"}
STATIC = {"/": "index.html", "/kiosk": "kiosk.html", "/tv": "tv.html", **{"/" + n: n for n in ("app.js", "new.js", "aim.js", "card.js", "sky3d.js", "three.min.js", "styles.css", "kiosk.js", "tv.js", "icon.svg", "manifest.webmanifest")}}
MAX_STREAMS = 4
UI_REV = hashlib.sha256(b"".join((HERE / "static" / n).read_bytes() for n in sorted(set(STATIC.values())))).hexdigest()[:12]
CSP = "default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; connect-src 'self'; img-src 'self' data: blob:; manifest-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'"
READ = ("/api/state", "/api/sky", "/api/history", "/api/stations"); LTS = "https://listentospace.com"      # all that ALLOW_WEB_ORIGIN opens, and only for reading
EXPORT = {"/api/export/%s.%s" % (k, f): (k, f) for k in survey.TABLES for f in ("csv", "json")}
COMPARE_EXPORT = {"/api/export/compare.json": "json", "/api/export/compare.csv": "csv"}
DEMO_SITE = (51.51, -0.13)                                               # London, as in positioning/demo.py
DEMO_STATIONS = (("London", 51.51, -0.13, 11), ("Tokyo", 35.68, 139.69, 14), ("Sao Paulo", -23.55, -46.63, 8), ("Cairo", 30.04, 31.24, 9), ("Sydney", -33.87, 151.21, 12), ("Berlin", 52.52, 13.4, 7), ("Mumbai", 19.08, 72.88, 10))
when = lambda s: datetime.datetime.fromisoformat(s).timestamp()


class Store:
    """latest results in memory; in live mode every record is also a line in DATA_DIR/live.jsonl (one older file is kept)"""
    PAGE = 300                                                           # detections that a page gets every 3 s. More are kept, because who sent a cell and what was heard in the last ten minutes is worked out from them: a board can hear 300 in ten minutes
    KEEP = dict(sat_detection=1500, sat_dwell=200, cell=200, cell_sib1=100, ble=60, addon=200, sdars=20)
    TAIL = 8 << 20                                                       # bytes of the log that load() reads: the last hours, and quick on a small computer

    def __init__(s, path=None, size=50 << 20):
        s.lock, s.path, s.size, s.lists, s.health, s.bands, s.rows, s.listeners = threading.Lock(), path, size, {k: collections.deque(maxlen=n) for k, n in s.KEEP.items()}, None, {}, collections.defaultdict(lambda: collections.deque(maxlen=60)), []

    def add(s, r):
        k = r["type"]; line = json.dumps(r, separators=(",", ":"), allow_nan=False) + "\n" if s.path and k != "health" else None
        with s.lock:
            if k == "health": s.health = {**(s.health or {}), **r}
            elif k == "band": s.bands[r["band"]] = r; s.rows[r["band"]].append([r["ts_utc"], r["avg_db"]])
            elif k in s.lists: s.lists[k].append(r)
            if line is not None:
                if s.path.exists() and s.path.stat().st_size > s.size: os.replace(s.path, str(s.path) + ".1")
                with open(os.open(s.path, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600), "a") as f: f.write(line)
        for f in s.listeners: f(r)

    def load(s, regional, mhz, take):
        """at the start: the newest records of the log back into memory, with their old times, so that the page is not empty after a restart. They are not logged again and no listener hears of them, so none is sent
        anywhere; take() gets each of them, for the tables of survey.py. Left out: bands and satellite frequencies that are not looked at any more, add-ons, which follow() reads again itself, and damaged lines"""
        chunks, used = [], 0
        for f in (s.path, pathlib.Path(str(s.path) + ".1")) if s.path else ():      # the newer file first, until there is enough
            try:
                with open(f, "rb") as h: size = h.seek(0, os.SEEK_END); cut = max(0, size - s.TAIL + used); h.seek(cut); q = h.read()
            except OSError: continue
            if cut: q = q.partition(b"\n")[2]
            chunks.append(q); used += len(q)
            if cut or used >= s.TAIL: break
        num = lambda v: isinstance(v, (int, float)) and not isinstance(v, bool)
        def no_nan(c): raise ValueError(c)
        for q in reversed(chunks):                                       # older file first, each split on its own so an incomplete last line of .1 never fuses into live.jsonl
            for l in q.splitlines():
                try:
                    r = json.loads(l, parse_constant=no_nan)
                    if not isinstance(r, dict): continue
                    k = r["type"]; when(r["ts_utc"])
                    if k == "band":
                        avg, pk, ctl = r["avg_db"], r["peak_db"], r["ctl_db"]
                        if r["band"] in regional and isinstance(avg, list) and len(avg) >= 2 and isinstance(pk, list) and len(pk) == len(avg) and (ctl is None or (isinstance(ctl, list) and len(ctl) == len(avg))) and num(r["f0_mhz"]) and num(r["step_mhz"]) and r["step_mhz"] > 0 and isinstance(r.get("lines"), list) and "control" in r and all(num(v) for v in avg) and all(num(v) for v in pk) and (ctl is None or all(num(v) for v in ctl)):
                            s.rows[r["band"]].append([r["ts_utc"], avg]); s.bands[r["band"]] = r
                    elif k in s.lists and k != "addon":
                        fc = r.get("fc_mhz")
                        if k.startswith("sat_") and (isinstance(fc, bool) or (fc is not None and fc not in mhz)): continue
                        if k == "sat_detection" and not (type(r["pci"]) is int and num(r["mib_sigma"])): continue
                        if k == "ble" and not (type(r["crc_ok"]) is int and "channel" in r and isinstance(r.get("companies"), list)): continue
                        if k == "sat_dwell" and not ("mode" in r and "cells" in r): continue
                        if k == "sdars" and not ("2320-2345" in regional and isinstance(r.get("carriers"), list)): continue
                        take(r); s.lists[k].append(r)
                except (AttributeError, KeyError, TypeError, ValueError): continue

    def state(s, most=0):
        """most: only what a page gets of the detections, see evidence.newest()"""
        with s.lock: state = dict(health=s.health, bands=dict(s.bands), **{k: list(v) for k, v in s.lists.items()})
        if most: state["sat_detection"] = evidence.newest(state["sat_detection"], time.time(), most)
        images = survey.sampling_images(state["cell"], state["cell_sib1"])
        for k in ("cell", "cell_sib1"):
            state[k] = [r for r in state[k] if r.get("tech", "LTE") != "LTE" or (r.get("fc_mhz"), r.get("pci")) not in images]
        return state

    def history(s, band):
        with s.lock: return list(s.rows.get(band, ()))


class Sky(threading.Thread):
    """every 15 s: what is above 5 degrees, its track, and whether the receiver has heard it. now: seen from the antenna, for the page of the owner. guests: the same for everybody else, seen from the middle of its area"""
    def __init__(s, cfg, store, demo, stop):
        super().__init__(daemon=True); s.cfg, s.store, s.demo, s.stop_, s.now, s.craft, s.t, s.skip = cfg, store, demo, stop, None, [], 0.0, {}; s.names = {}; s.module = evidence.Module(store.path and store.path.with_name("gnss.jsonl")); s.guests = s.records = None; s.mapped = 0.0; s.middle = guests.middle(cfg["LAT"], cfg["LON"]); s.away = P._site(*s.middle, 0.0)      # without the height of the antenna, which would tell something, too

    def judge(s, r):
        """who sent a decoded cell (attribution.py), with the place and the elements of this moment. The verdict stays with the record. Its frequency counts only while the crystal correction is fresh, and from
        where the last LTE towers put 0: the correction in use follows them in steps of up to 0.5 ppm, 1 kHz up here, and a ground tower would be off by that"""
        if r["type"] == "sat_detection" and r.get("sib1"):
            hz, ppm = r.get("doppler_hz"), r.get("cal_tower_ppm"); fresh = (r.get("cal_age_s") or 0) <= receiver.CAL_AGE
            if hz is not None and ppm is not None: hz = round(hz + (ppm - r["clock_ppm"]) * r["fc_mhz"])
            rate = r["drift_hz_s"] if (r.get("drift_error_hz_s") or 0) <= attribution.RATE / 2 else None      # twice its error has to fit into the motion that is asked for. A satellite that was there for only a second or two has a drift by chance, and that must not name it
            r["match"] = attribution.judge(r["sib1"]["enb_id"], when(r["ts_utc"]), rate, [q["match"] for q in s.store.state()["sat_detection"] if q.get("match")], s.craft if s.cfg["LAT"] or s.cfg["LON"] else (), P.look, doppler_hz=hz, cal_source=r.get("cal_source") if fresh else None, plmns=r["sib1"].get("plmns"), fc_mhz=r.get("fc_mhz"))
        if r["type"] == "sat_detection" and not (r.get("match") or {}).get("name"): r["could_be"] = len(s.above(when(r["ts_utc"])))      # so many satellites were up, and it may have been any of them
        return r

    def heard(s, now):
        """-> the satellites that the last ten minutes had a message of, with the step of evidence.py that each one reached, and what there is of SiriusXM"""
        S = s.store.state(); H = {}
        for r in S["sat_detection"]:
            m = r.get("match")
            if m and m["name"] and 0 <= now - when(r["ts_utc"]) < 600 and not (H.get(m["name"], {}).get("tier") == "decoded" and m["tier"] != attribution.MOVING): H[m["name"]] = dict(tier="decoded" if m["tier"] == attribution.MOVING else "carrier", step=evidence.step(r), says=evidence.says(evidence.step(r)), utc=r["ts_utc"], note="SIB1 of cell %d decoded at %s UTC, when it stood %.0f\u00b0 up: %s" % (r["pci"], r["ts_utc"][11:19], m["el"], m["why"]))
        return H, evidence.siriusxm(S, now)

    def look(s, now):
        up, away = [], []
        for c in s.craft:
            if s.skip.get(c.norad, 0) > now: continue
            low = c.period < 200; step, n = (20, 40) if low else (900, 5); rv = functools.cache(lambda k: c.sat.rv(now + k * step))      # the costly part, once for both places
            for L, site in ((up, None),) if c.gid == "local" else ((up, None), (away, s.away)):
                try:
                    el, az, km, fd, alt, v = c.look(*rv(0), now, site)
                    if el < 5:
                        if el < -20: s.skip[c.norad] = now + (120 if low else 900)      # too low to come up meanwhile, for both
                        continue
                    T = []
                    for k in range(-6 if low else -2, n + 1):
                        e, a, *_ = P.look_rv(*rv(k), now + k * step, site)
                        if e >= 0: T.append([k * step, round(a, 1), round(e, 1)])
                        elif k > 0: T.append([k * step, round(a, 1), round(e, 1)]); break
                except (ValueError, ZeroDivisionError): continue
                L.append(dict(name=c.name, short=spacecraft.short(c.name, c.norad), nav=spacecraft.number(c.name, c.norad), g=c.gid, el=round(el, 1), az=round(az, 1), km=round(km), alt=round(alt), v=round(v, 2), dop=None if fd is None else round(fd), trk=T, age_h=round((now - c.sat.epoch) / 3600, 1)))
        H, sx = s.heard(now); swap = {}
        if s.demo:                                                        # the synthetic recording names two satellites: give their names to invented ones that are high up now, and keep them there
            D = {c["name"]: c for c in up if c["g"] == "d2c"}
            for n in list(s.names):
                if n not in H: del s.names[n]
            for n in H:
                if D.get(s.names.get(n), {}).get("el", 0) < 30:
                    used = set(H) | set(s.names.values())
                    pick = max((c for c in D.values() if c["name"] not in used), key=lambda c: c["el"], default=None)
                    if pick: s.names[n] = pick["name"]
                    else: s.names.pop(n, None)
            for k, v in s.names.items():
                if k != v: swap[v] = k; swap[k] = v
            for c in (*up, *away): c["name"] = swap.get(c["name"], c["name"]); c["short"] = spacecraft.short(c["name"])
        for c in (*up, *away): c["heard"] = H.get(c["name"])
        g = s.module.now(now); up = evidence.by_module(evidence.one_mark(up, sx), g); away = evidence.one_mark(away, sx)      # what a GPS module hears is not for guests
        for L in (up, away): L.sort(key=lambda c: (-(c["heard"]["step"] or 1) if c["heard"] else 0, -c["el"]))
        groups = [dict(id=k, name="Invented geostationary" if s.demo and k == "sxm" else spacecraft.GROUPS[k][0]) for k in dict.fromkeys(c.gid for c in s.craft)]; cards = lambda L: (lambda names: {swap.get(c.name, c.name): [c.gid] + c.card() for c in s.craft if swap.get(c.name, c.name) in names})({u["name"] for u in L})
        if s.records and g and g["age_s"] < 30 and now - s.mapped > 60: s.mapped = now; s.records.module([(c["el"], c["az"], c["nav"][1] in g["heard"][c["nav"][0]]) for c in up if c["nav"] and c["nav"][0] in g["heard"]], now)      # only of the systems that this module knows
        s.now = dict(epoch=now, up=up, gnss=g, groups=groups, craft=cards(up)); s.guests = guests.sky(now, away, groups=[q for q in groups if q["id"] != "local"], craft=cards(away))

    def above(s, t):
        """-> [(name, elevation, azimuth)] of the Direct to Cell satellites at a moment of the last two minutes, from the tracks of the last look around"""
        K = s.now; L = []
        for c in K["up"] if K else ():
            if c["g"] != "d2c": continue
            for (t0, a0, e0), (t1, a1, e1) in zip(c["trk"], c["trk"][1:]):
                if t0 <= t - K["epoch"] < t1: f = (t - K["epoch"] - t0) / (t1 - t0); L.append((c["name"], e0 + (e1 - e0) * f, (a0 + ((a1 - a0 + 540) % 360 - 180) * f) % 360)); break
        return [q for q in L if q[1] >= 5]

    def run(s):
        P.set_site(s.cfg["LAT"], s.cfg["LON"], s.cfg["ALT_KM"])
        while not s.stop_.is_set():
            now = time.time()
            if now - s.t > (3600 if s.craft else 300):
                s.craft = spacecraft.parse("d2c", demo_constellation.text(now)) + spacecraft.parse("sxm", demo_constellation.geo_text(now)) if s.demo else spacecraft.catalogue(s.cfg["DATA_DIR"] + "/tle", receiver.log); s.t = now; s.skip = {}
                for c in s.craft: c.mhz = s.cfg["SAT_FREQ_MHZ"] if c.gid == "d2c" else c.mhz      # for the Doppler
            s.look(now); s.stop_.wait(15)


def replay(store, stop):
    """the demo feed: at once as if all of it had just happened (when this returns), then again and again at its own speed"""
    L = [json.loads(l) for l in (HERE.parent / "samples/demo_feed.jsonl").read_text().splitlines()]; span = L[-1]["at"] + 3; now = time.time()
    put = lambda r, t: store.add({**{k: v for k, v in r.items() if k != "at"}, "ts_utc": receiver.utc(t), **({"port": "synthetic"} if r["type"] == "health" else {"match": attribution.demo(r["sib1"]["enb_id"])} if r.get("sib1") else {})})
    for r in L: put(r, now - span + r["at"])

    def again(t0):
        while True:
            for r in L:
                if stop.wait(max(0, t0 + r["at"] - time.monotonic())): return
                put(r, time.time())
            t0 = max(t0 + span, time.monotonic())
    threading.Thread(target=again, args=(time.monotonic(),), daemon=True).start()


def follow(store, cfg, stop):
    """records of optional external hardware: DATA_DIR/addons/<name>.jsonl, written by addon_pipe.py"""
    at = {n.strip(): (None, None) for n in cfg["ADDONS"].split(",") if n.strip()}      # start() has checked the names
    while at and not stop.wait(1):
        for n, (ino, pos) in list(at.items()):
            f = pathlib.Path(cfg["DATA_DIR"]) / "addons" / (n + ".jsonl")
            try:
                st = f.stat(); key, size = (st.st_dev, st.st_ino), st.st_size
                pos = max(0, size - 65536) if pos is None or ino != key or pos > size else pos
                with open(f, "rb") as h: h.seek(pos); b = h.read(1 << 20)
            except OSError: continue
            nl = b.rfind(b"\n")
            if nl < 0:
                if len(b) == (1 << 20): at[n] = (key, pos + len(b))
                continue
            b = b[:nl + 1]; at[n] = (key, pos + len(b))
            for l in b.splitlines():
                try:
                    r = json.loads(l, parse_constant=lambda _: None)
                    if not isinstance(r, dict): continue
                    ts = receiver.utc(when(r["ts_utc"]))
                    fm = r.get("freq_mhz")
                    if fm is not None:
                        if isinstance(fm, bool): continue
                        fm = float(fm)
                        if not math.isfinite(fm): fm = None
                    store.add(dict(type="addon", source=n, ts_utc=ts, title=str(r["title"])[:80], detail=str(r.get("detail", ""))[:300], freq_mhz=fm, **({"value": str(r["value"])[:12], "tier": r["tier"] if r.get("tier") in ("decoded", "carrier") else None} if r.get("value") else {})))
                except (ValueError, KeyError, TypeError): continue


class Network(threading.Thread):
    def __init__(s, url, stop): super().__init__(daemon=True); s.url, s.stop_, s.list, s.status = url, stop, [], "waiting"
    def run(s):
        while not s.stop_.is_set():
            try: s.list = federation.stations(s.url); s.status = "connected"
            except (OSError, ValueError, http.client.HTTPException) as e: s.status = "no answer: " + type(e).__name__
            s.stop_.wait(60)


class Handler(BaseHTTPRequestHandler):
    server_version, sys_version, timeout = "observatory", "", 30
    def log_message(s, *a): pass

    def answer(s, code, b, kind="application/json", **more):
        if not isinstance(b, bytes): b = json.dumps(b, separators=(",", ":"), allow_nan=False).encode()
        if len(b) > 4096 and not kind.startswith("image/") and "gzip" in (s.headers.get("Accept-Encoding") or ""): b = gzip.compress(b, 1); more["Content-Encoding"] = "gzip"      # the page asks for the state every 3 s, and that of a busy station is half a megabyte
        s.send_response(code)
        for k, v in (("Content-Type", kind), ("Content-Length", str(len(b))), ("Cache-Control", "no-store"), ("X-Content-Type-Options", "nosniff"), ("Referrer-Policy", "no-referrer"), ("Content-Security-Policy", CSP), *more.items()): s.send_header(k, v)
        s.end_headers(); s.wfile.write(b)

    def mine(s):
        """only names of this computer: another web page must not reach this server under a name of its own"""
        hs = s.headers.get_all("Host") or []
        if len(hs) != 1: return False
        raw = hs[0].strip()
        if not raw or any(c in raw for c in "@/\\?# \t\r\n"): return False
        try: u = urllib.parse.urlsplit("//" + raw); h = (u.hostname or "").lower(); _ = u.port
        except ValueError: return False
        if h in s.server.app["names"]: return True
        try: ipaddress.ip_address(h); return True
        except ValueError: return False

    def guest(s, path):
        """headers for the one foreign web page that may read, none for everybody else. The browser enforces the rest"""
        o = s.server.app["cfg"]["ALLOW_WEB_ORIGIN"]; return {"Access-Control-Allow-Origin": o, "Vary": "Origin", "Access-Control-Allow-Private-Network": "true"} if o and path in READ and s.headers.get_all("Origin") == [o] else {}

    def own_page(s):
        """no Origin, or exactly one: this page, under the name it was opened with"""
        origins = s.headers.get_all("Origin") or []
        try: u = urllib.parse.urlsplit(origins[0]) if len(origins) == 1 else None
        except ValueError: return False
        return not origins or bool(u) and u.scheme in ("http", "https") and u.netloc.lower() == (s.headers.get("Host") or "").strip().lower()

    def owner(s, u):
        """asked by the page of this station, here or on another computer of the network, for the eyes of its owner. Not for a foreign page, not even for one that may read, and not when the page itself asks for what guests may see: ?for=guests"""
        return not s.guest(u.path) and s.own_page() and u.query != "for=guests" and all(v.strip().lower() in ('same-origin', 'none') for v in s.headers.get_all('Sec-Fetch-Site') or [])

    def address(s):
        """where a phone in the same network can open this page: the address that this page was opened with, or that of the computer. None if the server listens to its own computer only"""
        c, at = s.server.app["cfg"], s.headers["Host"].strip(); port = s.server.server_address[1]
        if local(c["HTTP_HOST"]): return None
        if local(urllib.parse.urlsplit("//" + at).hostname):
            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as q:
                try: q.connect(("192.0.2.1", 9)); at = "%s:%d" % (q.getsockname()[0], port)      # sends nothing, UDP has no handshake: it only asks the computer which of its addresses it would use
                except OSError: at = "%s.local:%d" % (socket.gethostname().split(".")[0], port)
        return "http://%s/" % at

    def do_OPTIONS(s):
        """the question a browser asks before a foreign page may read"""
        g = s.guest(urllib.parse.urlsplit(s.path).path)
        if not s.mine() or not g or s.headers.get("Access-Control-Request-Method") != "GET": return s.answer(403, dict(error="only from this page"))
        s.answer(200, b"", **g, **{"Access-Control-Allow-Methods": "GET"})

    def do_GET(s):
        A = s.server.app; u = urllib.parse.urlsplit(s.path)
        if not s.mine(): return s.answer(421, dict(error="unknown host name"))
        g = s.guest(u.path)
        if u.path in STATIC: f = HERE / "static" / STATIC[u.path]; return s.answer(200, f.read_bytes(), TYPES[f.suffix])
        if u.path == "/api/state":
            c = A["cfg"]; o = A["orders"]; r = A["reporter"]; n = A["network"]
            state = A["store"].state(Store.PAGE); own = s.owner(u); member = A.get('member_sender'); lat, lon = (c["LAT"], c["LON"]) if own else A["sky"].middle; state["sat_detection"] = [dict(q, step=evidence.step(q)) for q in state["sat_detection"]]
            if own: a = A["aim"]; on = a.on; state.update(names=survey.names(state), first=A["records"].d["first"], aim=on["name"] if on and a.board else None, member_sharing=member.read_status() if member else {'sharing': False, 'state': 'off', 'last_accepted_utc_slot': None}, others=member.others if member else {}, sharing=dict(on=bool(r), precision=c["SHARE_LOCATION_PRECISION"], status=r.status if r else "off"), network=n.status if n else "demo" if A["demo"] else "off")
            else: state = guests.state(state)
            return s.answer(200, dict(now=time.time(), ui_rev=UI_REV, mode="demo" if A["demo"] else "live", rx_only=True, region=c["REGION"], sat_mhz=c["SAT_FREQ_MHZ"], site=dict(lat=lat, lon=lon, set=bool(c["LAT"] or c["LON"])), ladder=evidence.STEPS, focus=o.now(), paused=o.paused, choices=o.BANDS, addons=[a.strip() for a in c["ADDONS"].split(",") if a.strip()], **state), **g)
        if u.path == "/api/sky": return s.answer(200, (A["sky"].now if s.owner(u) else A["sky"].guests) or dict(epoch=time.time(), up=[], gnss=None, groups=[], craft={}), **g)
        if u.path == "/api/records": return s.answer(200, A["records"].page(time.time(), [q.name for q in A["sky"].craft if q.gid == "d2c"])) if s.owner(u) else s.answer(403, dict(error="only from this page"))
        if u.path == "/api/history": return s.answer(200, A["store"].history(urllib.parse.parse_qs(u.query).get("band", [""])[0]), **g)
        if u.path == "/api/stations": return s.answer(200, A["network"].list if A["network"] else A["demo_stations"], **g)
        if u.path in ("/api/aim", "/api/aim/live"):                      # the masts around here tell the region, so this is not for a foreign page either
            if not s.owner(u): return s.answer(403, dict(error="only from this page"))
            if u.path == "/api/aim/live": return s.live()
            m = A["aim"]; on = m.on; return s.answer(200, dict(on=on and on["id"], left_s=m.left(), open=s.address(), targets=m.list()))
        if u.path == "/api/kiosk/config": return s.answer(200, A["kiosk"].now)
        if u.path in ("/api/frame.png", "/api/frame.bmp", "/api/frame.jpg"): return s.frame(u)
        if u.path == "/api/stream.mjpeg": return s.stream(u)
        if u.path in EXPORT: return s.export(*EXPORT[u.path])
        if u.path in COMPARE_EXPORT: return s.export_compare(u, COMPARE_EXPORT[u.path])
        if u.path == "/icon.png": return s.answer(200, A["icon"](), "image/png")
        s.answer(404, dict(error="not found"))

    def frame(s, u):
        """one picture. Refresh-Seconds tells a display when to come back, so that this, too, is set from the page"""
        A = s.server.app; c = A["kiosk"].now; kind = u.path[-3:]
        try: o = frame_render.options(u.query, c)
        except ValueError as e: return s.answer(400, dict(error=str(e)[:200]))
        try: b = A["frames"].get(kind, o, lambda: frame_render.scene(A["store"].state(), A["sky"].guests, time.time(), A["demo"], A["orders"].paused))
        except frame_render.Busy: return s.answer(503, dict(error="busy, ask again"), **{"Retry-After": "10"})
        s.answer(200, b, "image/jpeg" if kind == "jpg" else "image/" + kind, **{"Refresh-Seconds": str(c["refresh_s"])})

    def stream(s, u):
        """live MJPEG stream for TVs, VLC, Kodi and Home Assistant. Bounded to MAX_STREAMS concurrent viewers"""
        A = s.server.app; c = A["kiosk"].now
        try:
            q = {k: v[-1] for k, v in urllib.parse.parse_qs(u.query, keep_blank_values=True, max_num_fields=20).items()}
            if "interval" in q:
                if not re.fullmatch(r"\d{1,4}", q["interval"], re.A): raise ValueError("interval: whole seconds, 2 to 300")
                interval = int(q["interval"])
                if not 2 <= interval <= 300: raise ValueError("interval: whole seconds, 2 to 300")
            else:
                interval = 5
            o = frame_render.options(u.query, {**c, "preset": "1280x720"})
        except ValueError as e: return s.answer(400, dict(error=str(e)[:200]))
        if not A["streams"].acquire(blocking=False): return s.answer(503, dict(error="too many streams"), **{"Retry-After": "10"})
        try:
            make = lambda: frame_render.scene(A["store"].state(), A["sky"].guests, time.time(), A["demo"], A["orders"].paused)
            try: b = A["frames"].get("mjpeg", o, make)
            except frame_render.Busy: return s.answer(503, dict(error="busy, ask again"), **{"Retry-After": "10"})
            s.close_connection = True
            s.send_response(200)
            for k, v in (("Content-Type", "multipart/x-mixed-replace; boundary=frame"), ("Cache-Control", "no-store"), ("X-Content-Type-Options", "nosniff"), ("Referrer-Policy", "no-referrer"), ("Content-Security-Policy", CSP), ("Connection", "close")): s.send_header(k, v)
            s.end_headers()
            while True:
                if b is not None:
                    s.wfile.write(b"--frame\r\nContent-Type: image/jpeg\r\nContent-Length: " + str(len(b)).encode("ascii") + b"\r\n\r\n" + b + b"\r\n")
                    s.wfile.flush()
                end = time.monotonic() + interval
                while not A["stop"].is_set():
                    left = end - time.monotonic()
                    if left <= 0: break
                    r, _, _ = select.select([s.connection], [], [], min(0.2, left))
                    if r and not s.connection.recv(1): return
                if A["stop"].is_set(): return
                try:
                    o = frame_render.options(u.query, {**A["kiosk"].now, "preset": "1280x720"})
                    b = A["frames"].get("mjpeg", o, make)
                except frame_render.Busy: b = None
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError, TimeoutError, OSError, ValueError): pass
        finally: A["streams"].release()

    def live(s):
        """what is measured while somebody aims, as Server-Sent Events. At once, not when a packet is full; and a phone that is gone without a word is noticed after 10 s"""
        A = s.server.app
        if not A["listeners"].acquire(blocking=False): return s.answer(503, dict(error="%d pages listen already" % aim.LISTENERS), **{"Retry-After": "10"})
        L = A["aim"].listen()
        try:
            s.close_connection = True; s.connection.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            if hasattr(socket, "TCP_USER_TIMEOUT"): s.connection.setsockopt(socket.IPPROTO_TCP, socket.TCP_USER_TIMEOUT, 10000)
            s.send_response(200)
            for k, v in (("Content-Type", "text/event-stream; charset=utf-8"), ("Cache-Control", "no-store"), ("X-Content-Type-Options", "nosniff"), ("Referrer-Policy", "no-referrer"), ("Content-Security-Policy", CSP), ("Connection", "close")): s.send_header(k, v)
            s.end_headers()
            for r in L:
                if A["stop"].is_set(): return
                s.wfile.write(b":\n\n" if r is None else b"data: " + json.dumps(r, separators=(",", ":"), allow_nan=False).encode() + b"\n\n")
        except (OSError, ValueError): pass                                # the page has gone
        finally: L.close(); A["listeners"].release()

    def export(s, kind, form):
        """what was heard, as a file to keep"""
        A = s.server.app; mode = "demo" if A["demo"] else "live"
        s.answer(200, survey.dump(kind, A["survey"].rows(kind), form, mode).encode(), "text/csv; charset=utf-8" if form == "csv" else "application/json", **{"Content-Disposition": 'attachment; filename="%s%s.%s"' % (kind, "-demo" * A["demo"], form)})

    def export_compare(s, u, form):
        """reproducible before/after comparison, local-only (not in READ, so ALLOW_WEB_ORIGIN never sees it)"""
        A = s.server.app
        try:
            raw_q = urllib.parse.parse_qs(u.query, keep_blank_values=True, max_num_fields=10)
            bad_keys = set(raw_q) - {"split", "label_a", "label_b"}
            if bad_keys: raise ValueError("unknown parameter: " + ", ".join(sorted(bad_keys)))
            if any(len(v) > 1 for v in raw_q.values()): raise ValueError("duplicate query parameter")
            split_spec = raw_q["split"][0] if "split" in raw_q else "auto"
            compare.parse_split_spec(split_spec)
            la = compare.clean_label(raw_q["label_a"][0], "Before") if "label_a" in raw_q else "Before"
            lb = compare.clean_label(raw_q["label_b"][0], "After") if "label_b" in raw_q else "After"
        except ValueError as e: return s.answer(400, dict(error=str(e)[:200]))
        if A["demo"]: paths, mode = [HERE.parent / "samples/demo_feed.jsonl"], "demo"
        else:
            base = pathlib.Path(A["cfg"]["DATA_DIR"]) / "live.jsonl"
            paths, mode = [p for p in (pathlib.Path(str(base) + ".1"), base) if p.is_file()], "live"
        try:
            report = compare.compare_split(paths, split=split_spec, label_a=la, label_b=lb, mode=mode, sat_mhz=A["cfg"]["SAT_FREQ_MHZ"], max_bytes=compare.DEFAULT_SERVER_MAX_BYTES)
        except OSError: return s.answer(500, dict(error="could not read log files"))
        payload = compare.dump_csv(report) if form == "csv" else compare.dump_json(report)
        s.answer(200, payload.encode("utf-8"), "text/csv; charset=utf-8" if form == "csv" else "application/json", **{"Content-Disposition": 'attachment; filename="compare%s.%s"' % ("-demo" * A["demo"], form)})

    def do_POST(s):
        o = s.server.app["orders"]
        if not s.mine() or s.headers.get_content_type() != "application/json" or not s.own_page(): return s.answer(403, dict(error="only from this page"))
        try:
            cl = s.headers.get_all("Content-Length") or []
            if len(cl) != 1 or not (cl[0].strip().isascii() and cl[0].strip().isdigit()): raise ValueError("bad Content-Length")
            n = int(cl[0].strip()); b = s.rfile.read(n) if 0 < n <= 1000 else b""
            q = json.loads(b.decode("utf-8"), parse_constant=lambda _: None) if 0 < n <= 1000 and len(b) == n else None
            if s.path == "/api/rx/focus" and isinstance(q, dict) and set(q) == {"band"}: o.focus(q["band"])
            elif s.path == "/api/rx/pause" and isinstance(q, dict) and set(q) == {"paused"} and isinstance(q["paused"], bool): o.paused = q["paused"]
            elif s.path == "/api/rx/aim" and isinstance(q, dict) and set(q) == {"target"} and isinstance(q["target"], (str, type(None))): s.server.app["aim"].start(q["target"])
            elif s.path == "/api/records/moved" and q == {}: s.server.app["records"].moved(time.time())
            elif s.path == "/api/kiosk/config": return s.answer(200, s.server.app["kiosk"].set(q))
            else: return s.answer(404, dict(error="there are three orders, /api/rx/focus {band}, /api/rx/pause {paused} and /api/rx/aim {target}, the look of the frames, /api/kiosk/config, and a new start for the map of the window, /api/records/moved {}"))
        except (ValueError, TypeError, RecursionError, TimeoutError) as e: return s.answer(400, dict(error=str(e)[:200]))
        except OSError: return s.answer(500, dict(error="the settings could not be saved"))
        s.answer(200, dict(ok=True))


def local(host):
    """only this computer can reach a page on this address"""
    try: return ipaddress.ip_address(host).is_loopback
    except ValueError: return host == "localhost"


def start(cfg, demo=False, period=federation.PERIOD):
    """-> HTTP server, not yet serving, and the event that stops everything"""
    stop = threading.Event()
    for n in (a.strip() for a in cfg["ADDONS"].split(",") if a.strip()):
        if not re.fullmatch(r"[a-z0-9-]{1,20}", n): raise SystemExit("ADDONS: %r" % n)
    if demo: cfg["REGION"], cfg["SAT_FREQ_MHZ"], cfg["SAT_FREQS_MHZ"], cfg["SKIP_BANDS"] = settings.DEFAULTS["REGION"], settings.DEFAULTS["SAT_FREQ_MHZ"], "", ""      # those of the synthetic recording
    if demo and not cfg["LAT"] and not cfg["LON"]: cfg["LAT"], cfg["LON"] = DEMO_SITE
    if not demo or cfg["AGGREGATOR_URL"]: pathlib.Path(cfg["DATA_DIR"]).mkdir(mode=0o700, parents=True, exist_ok=True)
    skip = receiver.skip_set(cfg); store = Store(None if demo else pathlib.Path(cfg["DATA_DIR"]) / "live.jsonl"); orders = receiver.Orders(cfg["REGION"], cfg["SAT_FREQ_MHZ"], skip); reporter = federation.Reporter(cfg, stop, demo, period) if cfg["AGGREGATOR_URL"] else None
    if reporter: store.listeners.append(reporter.add)
    freqs = [float(x) for x in str(cfg.get("SAT_FREQS_MHZ", "")).split(",") if x.strip()]; heard = survey.Survey(cfg["SAT_FREQ_MHZ"], freqs); store.load([k for k in receiver.bands.REGIONS[cfg["REGION"]] if k not in skip], freqs or [cfg["SAT_FREQ_MHZ"]], heard.add); store.listeners.append(heard.add)
    view = cfg["NETWORK_VIEW_URL"] or cfg["AGGREGATOR_URL"]; network = Network(federation.base(view), stop) if view else None; sky = Sky(cfg, store, demo, stop)
    try: H = ThreadingHTTPServer((cfg["HTTP_HOST"], cfg["HTTP_PORT"]), Handler)
    except OSError as e: raise SystemExit("The page cannot open on %s, port %d: %s.%s" % (cfg["HTTP_HOST"], cfg["HTTP_PORT"], e.strerror or e, " Most likely an observatory is running already. Stop it first: Ctrl+C in its window or, if it is a service, sudo systemctl stop space-observatory. Or take another port: --port %d" % (cfg["HTTP_PORT"] + 1) if e.errno == errno.EADDRINUSE else "")) from None
    H.daemon_threads = True; data = pathlib.Path(cfg["DATA_DIR"]); own = sky.records = records.Records(None if demo else data / "records.json", {cfg["SAT_FREQ_MHZ"], *freqs}, sky.above); store.listeners.append(own.add)
    me = socket.gethostname().lower().split(".")[0]; names = {"localhost", cfg["HTTP_HOST"].lower()} | (set() if local(cfg["HTTP_HOST"]) else {me, me + ".local"})      # on the network this computer also answers to its own name
    kiosk = frame_render.Config(None if demo else pathlib.Path(cfg["DATA_DIR"]) / "kiosk.json"); grid = federation.schema.to_grid; H.app = dict(kiosk=kiosk, survey=heard, frames=frame_render.Frames(), streams=threading.BoundedSemaphore(MAX_STREAMS), listeners=threading.BoundedSemaphore(aim.LISTENERS), aim=aim.Aim(orders, lambda gnss: aim.targets(cfg, store.state()["bands"], heard.rows("towers"), gnss, (store.health or {}).get("antenna_switch") is not False), lambda: store.health), stop=stop, icon=functools.cache(lambda: frame_render.icon(512)), cfg=cfg, names=names, demo=demo, records=own, store=store, orders=orders, reporter=reporter, network=network, sky=sky, demo_stations=[dict(id="%012x" % i, name=n, lat=grid(a, o, "grid")[0], lon=grid(a, o, "grid")[1], last_seen=time.time() - 37 * i, hardware=["esp32-c6", "demo"], cells=k, sib1=k // 2, best_sigma=20 + 3 * k) for i, (n, a, o, k) in enumerate(DEMO_STATIONS)] if demo else [])
    if demo: replay(store, stop); threading.Thread(target=aim.demo, args=(H.app["aim"], stop), daemon=True).start()
    if own.fresh and not demo: threading.Thread(target=own.history, args=([(f, f.stat().st_size) for f in (data / "live.jsonl.1", data / "live.jsonl") if f.exists()],), daemon=True).start()
    if cfg["ADDONS"].strip(): threading.Thread(target=follow, args=(store, cfg, stop), daemon=True).start()
    if cfg["GNSS_PORT"] and not demo: threading.Thread(target=gnss_pipe.keep, args=(gnss_pipe.records(gnss_pipe.listen(cfg["GNSS_PORT"], int(cfg["GNSS_BAUD"] or 9600), stop), fresh=H.app["aim"].module), pathlib.Path(cfg["DATA_DIR"]) / "gnss.jsonl"), daemon=True).start()
    sky.start(); network and network.start(); return H, stop


def main():
    a = argparse.ArgumentParser(allow_abbrev=False, description="ESP32 space observatory"); a.add_argument("--demo", action="store_true", help="synthetic signals, no hardware"); a.add_argument("--host", help="address to listen on; default 127.0.0.1, only this computer. 0.0.0.0: every computer in your network"); a.add_argument("--port", type=int, help="default 8080")
    a.add_argument("--region", type=str.upper, choices=settings.REGIONS, help="cellular bands to look at; default US. EU: ITU Region 1, APAC: ITU Region 3, AU: Australia"); a.add_argument("--allow-listentospace", action="store_true", help="let the web page %s read this station in your browser, for the middle of your area and not for the place of your antenna; it cannot give orders" % LTS)
    sharing = a.add_mutually_exclusive_group()
    sharing.add_argument('--share-listentospace-public', action='store_true', help='opt in to public rounded station summaries and recent decoded craft for this live run (docs/JOIN_LISTENTOSPACE.md)')
    sharing.add_argument('--preview-listentospace-public', action='store_true', help='run as usual and show in the terminal, for every ten minutes, exactly the JSON that would become public on ListenToSpace.com with the same options and .env. Enrolls nothing, reads no key, sends nothing there')
    sharing.add_argument('--withdraw-listentospace-public', action='store_true', help='withdraw this station’s public view without starting the receiver')
    a.add_argument('--share-coarse-grid', metavar='GRID', help='also consent to showing this four-character Maidenhead cell and how well the station receives (docs/JOIN_LISTENTOSPACE.md); default is no location')
    a.add_argument('--share-reception-history', action='store_true', help='also consent to keeping daily totals of that cell on the public reception map for a year (docs/JOIN_LISTENTOSPACE.md); it has to be the cell of your LAT and LON; default is no history')
    a.add_argument('--share-gnss-satellites', action='store_true', help='also consent to showing the satellites that an optional GPS module hears, not the radio of the ESP32: GPS, BeiDou, Galileo, GLONASS and QZSS, as far as the module can (docs/OPTIONAL_HARDWARE.md). Never the position, but the list shows roughly in which region of the Earth you are; default is off')
    a.add_argument('--share-siriusxm', action='store_true', help='also consent to showing carrier energy on SiriusXM satellite frequencies (not decoded). A board without an antenna switch, such as an ESP32-S3, needs NumPy for it; default is off')
    A = a.parse_args(); enabled, preview = A.share_listentospace_public, A.preview_listentospace_public
    more = [o for o, on in (('--share-coarse-grid', A.share_coarse_grid is not None), ('--share-reception-history', A.share_reception_history), ('--share-gnss-satellites', A.share_gnss_satellites), ('--share-siriusxm', A.share_siriusxm)) if on]
    if A.withdraw_listentospace_public:
        if A.demo or more: a.error('withdrawal does not take demo, location, satellite or history options')
        try:
            code = member_sender.withdraw_public()
            why = f'ListenToSpace returned HTTP {code}'
        except member_sender.FAILURES as e:
            code, why = None, member_sender.reason(e)
        if code != 204:
            a.error(f'public withdrawal not acknowledged: {why}; stop public sharing so its card expires, and try again: a history stays until the site acknowledges')
        print('Public station withdrawal acknowledged. The next run with --share-listentospace-public or SHARE_LISTENTOSPACE_PUBLIC=1 shares again.')
        return
    cli_grid = A.share_coarse_grid
    if A.demo and (enabled or preview or more): a.error('sharing needs a real board, not --demo, and so does its preview')
    cfg = settings.load({**os.environ, **({"OBSERVATORY_HOST": A.host} if A.host else {}), **({"OBSERVATORY_PORT": str(A.port)} if A.port is not None else {}), **({"OBSERVATORY_REGION": A.region} if A.region else {}), **({"ALLOW_WEB_ORIGIN": LTS} if A.allow_listentospace else {}), **({"SHARE_LISTENTOSPACE_PUBLIC": "1"} if enabled else {}), **({"SHARE_COARSE_GRID": cli_grid} if cli_grid is not None else {}), **({"SHARE_RECEPTION_HISTORY": "1"} if A.share_reception_history else {}), **({"SHARE_GNSS_SATELLITES": "1"} if A.share_gnss_satellites else {}), **({"SHARE_SIRIUSXM": "1"} if A.share_siriusxm else {})}); region = cfg["REGION"]
    if A.demo: cfg["SHARE_LISTENTOSPACE_PUBLIC"] = ""      # synthetic signals are not shared, whatever .env says, and without this none of the other settings counts
    enabled = preview or bool(cfg["SHARE_LISTENTOSPACE_PUBLIC"])      # from here on: reports are put together, to be sent or, in a preview, only to be shown
    if more and not enabled: a.error('%s needs public sharing: --share-listentospace-public or SHARE_LISTENTOSPACE_PUBLIC=1. To see first what it would show: --preview-listentospace-public' % more[0])
    A.share_coarse_grid = (cfg["SHARE_COARSE_GRID"] or None) if enabled else None      # from here on: the option or, without one, the setting; ignored when sharing is off
    A.share_reception_history = enabled and bool(cfg["SHARE_RECEPTION_HISTORY"])
    gnss = pathlib.Path(cfg["DATA_DIR"]) / "gnss.jsonl" if enabled and cfg["SHARE_GNSS_SATELLITES"] else None; siriusxm = enabled and bool(cfg["SHARE_SIRIUSXM"])
    if A.share_reception_history and (why := member_sender.no_history(cfg["LAT"], cfg["LON"], A.share_coarse_grid)):      # a report without this consent deletes the earlier days of the station, so a mistake must not end in one
        a.error(f'daily totals for the reception map (--share-reception-history or SHARE_RECEPTION_HISTORY): {why}. Nothing was sent. Sharing without them deletes the earlier days of this station')
    if not A.demo: receiver.ready()
    member_bearer = unenrolled = None
    if enabled and not preview:
        try:
            station_home = member_sender.auto_directory()
            if station_home.resolve().is_relative_to(HERE.parent):
                raise ValueError('station credentials must be outside checkout')
            member_bearer, unenrolled = member_sender.open_enrollment(station_home)
        except member_sender.FAILURES as e:
            a.error(f'public sharing did not start, no reports were sent: {member_sender.reason(e)}')
    H, stop = start(cfg, A.demo); print("%s on http://%s:%d/" % ("DEMO, all signals synthetic," if A.demo else "observatory", *H.server_address[:2]), flush=True)
    if not local(cfg["HTTP_HOST"]): print("open to your network: http://%s.local:%d/ or the address of this computer. No login, and the page shows where your antenna is: keep it off the internet" % (socket.gethostname().split(".")[0], H.server_address[1]), flush=True)
    if region != "US": print("region %s%s" % (region, ": for a real receiver only, the synthetic recording has the US bands" if A.demo else ""), flush=True)
    if cfg["ALLOW_WEB_ORIGIN"]: print("%s may read this station in your browser. It gets the middle of your area, not the place of your antenna, and cannot give orders" % cfg["ALLOW_WEB_ORIGIN"], flush=True)
    if not A.demo and not (cfg["LAT"] or cfg["LON"]): print("LAT and LON are not set (.env): the sky view is drawn for 0, 0", flush=True)
    print("private collector: " + (cfg["AGGREGATOR_URL"] + ", place: " + cfg["SHARE_LOCATION_PRECISION"] if cfg["AGGREGATOR_URL"] else cfg["NETWORK_VIEW_URL"] + ", view only" if cfg["NETWORK_VIEW_URL"] else "off"), flush=True)
    parts = ["cell " + A.share_coarse_grid if A.share_coarse_grid else "no place"] + A.share_reception_history * ["daily totals kept for a year"] + bool(gnss) * ["satellites that the GPS module hears"] + siriusxm * [member_sender.ORIGIN["siriusxm"]]
    each = "every 10 min, next window at %s UTC, %s)" % (member_sender.window(int(time.time()) // member_sender.SLOT + 1), ", ".join(parts))
    print("demo mode: ListenToSpace public sharing off (synthetic signals)" if A.demo else "ListenToSpace.com public sharing: " + ("off" if not enabled else "PREVIEW (nothing is sent and no key is read; what would become public is shown here " + each if preview else "ON (%s, headless background sender, no browser needed; sends " % ("not enrolled yet: %s; tries again by itself" % unenrolled if unenrolled else "enrolled") + each), flush=True)
    code = []
    if not A.demo:
        member = None
        if enabled:
            site = P._site(*member_sender.grid_centre(A.share_coarse_grid), 0.0) if A.share_coarse_grid else None
            def cell_el(n, t):
                for c in H.app['sky'].craft:
                    if c.norad == n:
                        try: return P.look(c.sat, t, site)[0]
                        except (ValueError, ZeroDivisionError): return None
                return None
            member = member_sender.Sender(member_bearer, A.share_coarse_grid, stop, cell_el, history=A.share_reception_history, gnss=gnss, siriusxm=siriusxm, preview=preview)
            H.app['member_sender'] = member
        def on_receive(event):
            H.app['store'].add(H.app['sky'].judge(event))
            if member is not None:
                member.observe(event)
        R = receiver.Receiver(cfg, on_receive, H.app['orders'], stop); R.aim = H.app['aim']

        def radio():
            try: R.run()
            except SystemExit as e: code.append(e.code)                   # transmit audit failed: the page stays and says so
        t = threading.Thread(target=radio); t.start()
    signal.signal(signal.SIGTERM, lambda *_: (stop.set(), threading.Thread(target=H.shutdown, daemon=True).start()))
    try: H.serve_forever()
    except KeyboardInterrupt: pass
    finally: H.server_close()
    stop.set()
    if not A.demo: t.join(60)
    H.app["records"].keep()
    return code[0] if code else 0


if __name__ == "__main__": sys.exit(main())

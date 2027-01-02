"""spacecraft.py: the satellites overhead, who runs them and what they are. Orbital elements are public files of CelesTrak, fetched once a day (Direct to Cell every 4 hours); without a network the last good copy is used.
Operator and type come from RULES by name or ELVEO by catalogue number. Launch number and orbit come from the elements themselves. Standard library only.
sgp4_passes.py leaves out the pull of Moon and Sun; against the reference library that costs at most 0.23 degrees within a day, also for GPS and geostationary orbits (checked 2026-12-25).
Copyright (C) 2026 Keven Crick. SPDX-License-Identifier: GPL-3.0-only"""
import csv, datetime, http.client, io, math, os, re, time, urllib.request
import sgp4_passes as P
URL = "https://celestrak.org/NORAD/elements/gp.php?%s&FORMAT=csv"; AGENT = "esp32-space-observatory/1.7.0 (+https://github.com/Keven-Crick/esp32-space-observatory)"
# csv: FORMAT=tle leaves out every satellite with a catalogue number from 100000 on, and those are the new ones since summer 2026
# id: name, downlink used for the Doppler prediction in MHz, queries, names to keep
GROUPS = {
    "d2c": ("Starlink Direct to Cell", 1992.5, ["GROUP=starlink"], r"\[DTC\]"),
    "sxm": ("SiriusXM", 2332.5, ["NAME=SXM", "NAME=XM-5", "NAME=FM-5", "NAME=FM-6"], r"^(SXM-(?!7\b)\d+|XM-5\b|FM-[56]\b)"),      # the radio of SXM-7 failed in 2021, before it went into service
    "gps": ("GPS", 1575.42, ["GROUP=gps-ops"], None), "glo": ("GLONASS", 1602.0, ["GROUP=glo-ops"], None), "gal": ("Galileo", 1575.42, ["GROUP=galileo"], None), "bds": ("BeiDou", 1561.098, ["GROUP=beidou"], None),
    "qzs": ("QZSS", 1575.42, ["NAME=QZS"], r"^QZS-(1R|[2-9]|\d\d)"),      # QZS-1 is retired
    "iss": ("Stations", 145.8, ["GROUP=stations"], r"^(ISS \(ZARYA\)|CSS \(TIANHE\))"),
    "wx": ("Weather", 1700.0, ["GROUP=weather"], r"^(NOAA|METEOR|METOP|GOES|EWS-G|DMSP|WSF|FENGYUN|HIMAWARI|METEOSAT|ELEKTRO|ARKTIKA|MTG)"),
    "com": ("Iridium, Globalstar, AST", 1626.0, ["GROUP=iridium-NEXT", "GROUP=globalstar", "GROUP=ast"], None),
    "elveo": ("Elveo Mobile", None, ["NAME=LYNK", "NAME=GEN1A", "NAME=OMNI-L"], None)}
# Public GP names are search terms. Membership and mission follow the catalogue number.
ELVEO = {
    55046: "Lynk Tower 3", 55034: "Lynk Tower 4", 59121: "Lynk Tower 5", 59123: "Lynk Tower 6",
    69004: "Lynk Gen1A-1", 69005: "Lynk Gen1A-2",
    52157: "Omnispace Spark-1, NTN demonstrator", 52771: "Omnispace Spark-2, NTN demonstrator",
}
FREQ = (("IRIDIUM", 1626.0), ("GLOBALSTAR", 2491.0), ("NOAA 2", 7812.0), ("METEOR", 137.9), ("CSS", 400.0))
RULES = [(re.compile(a), b, c) for a, b, c in (
    (r"^DEMO", "nobody", "invented for the demo"), (r"^STARLINK", "SpaceX", "Starlink v2 Mini, Direct to Cell"), (r"^SXM-", "SiriusXM", "Maxar SSL-1300"), (r"^XM-5", "SiriusXM", "Loral SSL-1300, spare"), (r"^FM-", "SiriusXM", "Sirius FM, Loral SSL-1300"),
    (r"^GPS BIIRM", "US Space Force", "GPS Block IIR-M"), (r"^GPS BIIR", "US Space Force", "GPS Block IIR"), (r"^GPS BIIF", "US Space Force", "GPS Block IIF"), (r"^GPS BIII", "US Space Force", "GPS Block III"),
    (r"^COSMOS .*K\)", "Roscosmos", "GLONASS-K"), (r"^COSMOS", "Roscosmos", "GLONASS-M"), (r"^GSAT01", "European Union, ESA", "Galileo IOV"), (r"^GSAT02", "European Union, ESA", "Galileo FOC"), (r"^BEIDOU-3", "China, CNSA", "BeiDou-3"), (r"^BEIDOU", "China, CNSA", "BeiDou-2"), (r"^QZS", "Japan, Cabinet Office", "QZSS, Michibiki"),
    (r"^ISS", "NASA, Roscosmos, ESA, JAXA, CSA", "International Space Station"), (r"^CSS", "China, CMSA", "Tiangong space station"), (r"^NOAA", "NOAA", "JPSS polar orbiter"), (r"^GOES", "NOAA", "GOES-R geostationary"), (r"^EWS-G", "US Space Force", "former GOES, geostationary"),
    (r"^DMSP|^WSF", "US Space Force", "military weather satellite"), (r"^METEOR", "Roscosmos", "Meteor-M polar orbiter"), (r"^ELEKTRO|^ARKTIKA", "Roscosmos", "weather satellite"), (r"^METOP", "EUMETSAT", "MetOp polar orbiter"), (r"^METEOSAT|^MTG", "EUMETSAT", "Meteosat geostationary"),
    (r"^FENGYUN", "China, CMA", "Fengyun weather satellite"), (r"^HIMAWARI", "Japan, JMA", "Himawari geostationary"), (r"^IRIDIUM", "Iridium", "Iridium NEXT, Thales Alenia Space"), (r"^GLOBALSTAR", "Globalstar", "second generation, Thales Alenia Space"),
    (r"^BLUEWALKER", "AST SpaceMobile", "BlueWalker 3 test satellite"), (r"^BLUEBIRD|^SPACEMOBILE", "AST SpaceMobile", "BlueBird"), (r".*", "not listed", "not listed"))]

# Which craft has which number in its system, those that a GPS module tells: 1, 2, 3 and so on from the left, - where there is none. As of 31 December 2026, from the list of the IGS (igs_satellite_metadata.snx, release 2448), without QZS-1, which is retired
NUMBERS = dict(
    gps="62339 28474 40294 43873 35752 39741 32711 40730 40105 41019 48859 29601 68791 46826 32260 27663 28874 44506 28190 67588 64202 26407 45854 38833 36585 40534 39166 55268 32384 39533 29486 41328",
    glo="37869 39155 37867 44850 43508 63130 37868 57517 40315 100744 46805 44299 101318 42939 43687 54377 41330 39620 54031 65590 40001 52984 100460 45358 32275 36111 36112 32395 36402 32393",
    gal="41550 41549 41860 41861 41862 59600 41859 41175 41174 49810 37846 37847 43567 40129 43564 61182 - 40128 38857 - 43055 40545 61183 - 43056 40544 43057 67160 59598 40890 43058 67162 43565 49809 - 43566",
    bds="56564 45344 45807 43683 - 44204 44337 44709 41434 43539 61186 58655 61187 58654 - - - - 43001 43002 43208 43207 43581 43582 43603 43602 43107 43108 43245 43246 44793 43622 43623 43648 43647 43706 43707 44794 44543 44542 44864 44865 - - - - - - - - - - - - - 40938 40749 40748",
    qzs="- 42738 42965 49336 - - 42917 62876 100270")
SYSTEMS = dict(gps="GPS", glo="GLONASS", gal="Galileo", bds="BeiDou", qzs="QZSS")
NUMBER = {int(n): (g, i) for g, l in NUMBERS.items() for i, n in enumerate(l.split(), 1) if n != "-"}      # catalogue number -> system and number in it


def pause(folder):
    """seconds until CelesTrak may be asked again, 0 = now. The file holds that moment, for all groups and also after a restart. One further away than refused() ever sets comes from a clock that was wrong"""
    try:
        with open(folder + "/.celestrak_backoff") as f: t = float(f.read()) - time.time()
    except (OSError, ValueError): return 0
    return t if 0 < t <= 21600 else 0


def refused(folder, e, log):
    """CelesTrak said no (403, 429) or is overloaded (5xx). Its rules (celestrak.org/usage-policy.php): stop asking at the first error, for 2 hours or 15 minutes; an address with 50 errors in 2 hours ends in its firewall. So no group is asked before the pause is over"""
    q = (e.headers or {}).get("Retry-After") or ""; wait = max(60, min(int(q[:9]), 21600)) if q.isdecimal() else 7200 if e.code < 500 else 900; path = folder + "/.celestrak_backoff"
    try:
        with open(path + ".tmp", "w") as f: f.write("%.3f\n" % (time.time() + wait))
        os.replace(path + ".tmp", path)
    except OSError as x: log("the pause for CelesTrak could not be kept:", type(x).__name__, x)
    log("CelesTrak %s (HTTP %d); pausing orbital-element refresh for %s. Reception and ListenToSpace sharing continue normally.%s" % ("rate-limited" if e.code < 500 else "overloaded", e.code, "%d hours" % (wait // 3600) if wait > 3600 and not wait % 3600 else "%d minutes" % math.ceil(wait / 60), "" if os.path.exists(folder + "/d2c.tle") else " Until then satellites are counted, not named."))


def two_lines(q):
    """a row of the CSV -> the two lines of a TLE, to the last character those that CelesTrak itself makes. From 100000 on the number begins with a letter, where they make none"""
    n, at = int(q["NORAD_CAT_ID"]), datetime.datetime.fromisoformat(q["EPOCH"]); cid = "%05d" % n if n < 100000 else P.LETTERS[n // 10000 - 10] + "%04d" % (n % 10000)
    plain = lambda x: ("%+.8f" % float(x)).replace("+0", " ").replace("-0", "-"); line = lambda t: t + str(sum(int(c) if c.isdigit() else c == "-" for c in t) % 10)
    def short(x): m, e = ("%+.4e" % float(x)).replace("+", " ", 1).split("e"); return m.replace(".", "") + ("%+d" % (int(e) + 1) if float(x) else "+0")      # -.12345E-4 is -12345-4
    return (line("1 %s%s %-8s %s%012.8f %s %s %s %s %4d" % (cid, q["CLASSIFICATION_TYPE"], q["OBJECT_ID"][2:4] + q["OBJECT_ID"][5:], at.strftime("%y"), (at - datetime.datetime(at.year, 1, 1)).total_seconds() / 86400 + 1, plain(q["MEAN_MOTION_DOT"]), short(q["MEAN_MOTION_DDOT"]), short(q["BSTAR"]), q["EPHEMERIS_TYPE"], int(q["ELEMENT_SET_NO"]) % 10000)),
            line("2 %s %8.4f %8.4f %07d %8.4f %8.4f %11.8f%5d" % (cid, float(q["INCLINATION"]), float(q["RA_OF_ASC_NODE"]), int(float(q["ECCENTRICITY"]) * 1e7 + .001), float(q["ARG_OF_PERICENTER"]), float(q["MEAN_ANOMALY"]), float(q["MEAN_MOTION"]), int(q["REV_AT_EPOCH"]) % 100000)))


def elements(text, keep, members=None):
    """the answer of CelesTrak -> name and two lines for each satellite whose name fits, as the files here have always kept them"""
    out = ""
    for q in csv.DictReader(io.StringIO(text)):
        try:
            if members is not None and int(q["NORAD_CAT_ID"]) not in members: continue
            if keep.search(q["OBJECT_NAME"]): out += "%s\n%s\n%s\n" % (q["OBJECT_NAME"].strip(), *two_lines(q))
        except (KeyError, TypeError, ValueError, IndexError) as e:
            if members is not None: raise ValueError("incomplete orbital record") from e
    return out


def merge_elveo(path, fresh):
    """Keep the latest orbit per ID even if a feed temporarily omits one craft.
    Sky.look checks each epoch separately, including those carried over from disk."""
    try:
        with open(path) as f: previous = f.read()
    except FileNotFoundError:
        previous = ""
    best = {}
    for text, downloaded in ((previous, False), (fresh, True)):
        lines = text.splitlines()
        for name, a, b in zip(lines[::3], lines[1::3], lines[2::3]):
            try:
                sat = P.Sat(name, a, b)
                if sat.norad != P.number(b): raise ValueError("inconsistent catalogue numbers")
            except (ValueError, IndexError, ZeroDivisionError, OverflowError) as e:
                if downloaded: raise ValueError("invalid Elveo orbit") from e
                continue
            if sat.norad in ELVEO and (sat.norad not in best or sat.epoch >= best[sat.norad][0]):
                best[sat.norad] = (sat.epoch, f"{name}\n{a}\n{b}\n")
    return "".join(record for _, record in best.values())


def fetch(gid, folder, log=print):
    """today's elements of one group, or the last good copy -> list of (name, line 1, line 2)"""
    path = "%s/%s.tle" % (folder, gid); os.makedirs(folder, mode=0o750, exist_ok=True); age = time.time() - os.path.getmtime(path) if os.path.exists(path) else 1e9
    limit = 14400 if gid == "d2c" else 86400; keep = re.compile(GROUPS[gid][3] or ".")
    members = ELVEO if gid == "elveo" else None
    if age > limit and not pause(folder):
        b = ""
        try:
            for q in GROUPS[gid][2]:
                with urllib.request.urlopen(urllib.request.Request(URL % q, headers={"User-Agent": AGENT}), timeout=30) as r:
                    raw = r.read(16 << 20); left = getattr(r, "length", None)      # read(n) says nothing when the connection ends early. length is what was announced and did not come
                    if left: raise http.client.IncompleteRead(raw, left)
                batch = elements(raw.decode("ascii", "replace"), keep, members)
                if members is not None and not batch: raise ValueError("no matching orbital records for " + q)
                b += batch; time.sleep(1)
            if not b: raise ValueError("no elements")
            if gid == "elveo": b = merge_elveo(path, b)
            with open(path + ".tmp", "w") as f: f.write(b)
            os.replace(path + ".tmp", path)
        except (OSError, ValueError, csv.Error, http.client.HTTPException) as e:
            code = getattr(e, "code", 0)                                  # of an HTTPError
            if code in (403, 429) or code >= 500: refused(folder, e, log)
            else:
                log("elements of", gid, "not refreshed:", type(e).__name__, e)
                if os.path.exists(path): os.utime(path, (time.time() - limit + 7200,) * 2)      # ask again in two hours; the age shown to people comes from the elements
    try:
        with open(path) as f: L = [l.rstrip() for l in f]
    except FileNotFoundError: return []
    out = {}
    for i in range(0, len(L) - 2, 3):
        if L[i + 1][:2] != "1 " or L[i + 2][:2] != "2 " or not keep.search(L[i]): continue
        if members is not None:
            try: norad = P.number(L[i + 1])
            except (ValueError, IndexError): continue
            if norad not in members: continue
        out[L[i + 1][2:7]] = (L[i].split("[")[0].strip(), L[i + 1], L[i + 2])
    return list(out.values())


def number(name, norad=None):
    """(system, number in it) of a navigation satellite, such as ("gal", 11), or None. The names of GPS and BeiDou have it in brackets, and those are newer than the table"""
    m = re.search(r"\((PRN |C)(\d+)\)", name); return ("gps" if m[1] == "PRN " else "bds", int(m[2])) if m else NUMBER.get(norad)


def short(name, norad=None):
    """a name that fits on a small screen: GPS 32, Galileo 11, for STARLINK-n only n, for all others the name without what stands in brackets"""
    q = number(name, norad); return "%s %d" % (SYSTEMS[q[0]], q[1]) if q else re.sub(r"^(STARLINK|DEMOSAT)-|\s*\(.*", "", name)


class Craft:
    def __init__(s, gid, name, a, b):
        s.sat = P.Sat(name, a, b); s.gid, s.name, s.norad = gid, name, s.sat.norad; y = a[9:11].strip(); s.cospar = "%s%s-%s" % ("19" if int(y) > 56 else "20", y, a[11:17].strip()) if y.isdigit() else None
        s.inc = round(math.degrees(s.sat.i), 1); s.period = 2 * math.pi / s.sat.n; s.mhz = next((f for k, f in FREQ if name.startswith(k)), GROUPS[gid][1]); s.operator, s.type = next((o, t) for r, o, t in RULES if r.search(name))
        if gid == "elveo":
            s.operator, s.type, s.mhz = "Elveo Mobile", ELVEO[s.norad], None

    def look(s, r, v, t, site=None):
        """elevation, azimuth, range km, Doppler Hz at its own frequency, altitude km, speed km/s. r, v = s.sat.rv(t); site as in sgp4_passes.look_rv"""
        el, az, km, fd = P.look_rv(r, v, t, site)
        doppler = fd * s.mhz * 1e6 / P.FC if s.mhz is not None else None
        return el, az, km, doppler, math.dist(r, (0, 0, 0)) - 6371.0, math.dist(v, (0, 0, 0))

    def card(s): return [s.norad, s.cospar, s.operator, s.type, s.inc, round((s.sat.a0 - 1) * P.RE), round(s.period, 1)]


def catalogue(folder, log=print, groups=GROUPS):
    out = []
    for gid in groups:
        for t in fetch(gid, folder, log):
            try: out.append(Craft(gid, *t))
            except (ValueError, ZeroDivisionError): log("bad elements:", t[0])
    return out


def parse(gid, text):
    """elements that are already here, for example the invented ones of positioning/demo_constellation.py"""
    L = text.splitlines(); return [Craft(gid, L[i].split("[")[0].strip(), L[i + 1], L[i + 2]) for i in range(0, len(L) - 2, 3)]

#!/usr/bin/env python3
"""test_network.py: the page, the pictures for photo frames, and the optional network. Off by default means off: with AGGREGATOR_URL empty no connection is made and no key is created. Then a round trip through a real
collector on a free local port, the rounding of places, and everything the collector must refuse. Also the regions, the one web page that may read when it is allowed to, sharing on ListenToSpace from a headless computer with everything else switched on, and what happens when CelesTrak says no; all without the internet. Exit code 0 only if all holds. Pure standard library.
Copyright (C) 2026 Keven Crick. SPDX-License-Identifier: GPL-3.0-only"""
import contextlib, copy, csv, functools, gzip, hashlib, http.client, importlib.util, io, json, operator, os, pathlib, random, re, shutil, socket, ssl, struct, subprocess, sys, tempfile, threading, time, types, urllib.error, urllib.request, zlib
R = pathlib.Path(__file__).resolve().parent.parent; sys.path.insert(0, str(R / "observatory"))
import addon_pipe, attribution, federation, frame_render, gnss_pipe, member_sender, receiver, records, server as page, settings, survey
bands = receiver.bands
schema = federation.schema
spec = importlib.util.spec_from_file_location("collector_server", R / "collector/server.py"); collector = importlib.util.module_from_spec(spec); spec.loader.exec_module(collector)
bad = []


def check(what, ok): print("PASS" if ok else "FAIL", what); ok or bad.append(what)


def tower_images():
    def cell(f, snr, pci=100, tech="LTE"):
        return dict(type="cell", ts_utc="2026-12-29T00:00:00Z", tier="sync", fc_mhz=f, pci=pci, tech=tech, snr_db=snr)
    main = cell(2635, 20)
    def views(rows, names):
        store, heard = page.Store(), survey.Survey()
        store.listeners.append(heard.add)
        for r in rows: store.add(r)
        for f, cid, code in names:
            store.add(dict(type="cell_sib1", ts_utc=main["ts_utc"], fc_mhz=f, pci=100, cell_id_hex=cid, plmns=[code]))
        state = store.state()
        return len(state["cell"]), len(state["cell_sib1"]), [r["network"] for r in heard.rows("towers")]
    first = (2635, "01", "722-07")
    check("16 MS/s images in both views", views([cell(2619, 13), main, cell(2651, -1)], [first, (2619, "01", "722-07")]) == (1, 1, ["Movistar Argentina"]))
    for name, other in (("ID", (2651, "02", "722-07")), ("network", (2651, "01", "722-34"))):
        check("PCI reuse: different " + name, views([main, cell(2651, 14)], [first, other])[:2] == (2, 2))
    check("Argentina names", views([main, cell(2651, 14)], [(2635, "01", "722-310"), (2651, "02", "722-34")])[2] == ["Claro Argentina", "Personal Argentina"])
    check("Brazil names", views([cell(1815, 11), cell(1835, 12), cell(2130, 13), cell(2635, 14), cell(2655, 15)], [(1815, "01", "724-02"), (1835, "02", "724-05"), (2130, "03", "724-06"), (2635, "04", "724-32"), (2655, "05", "724-21")])[2] == ["TIM Brazil", "Claro Brazil", "Vivo Brazil", "Algar Telecom", "Ligue Telecom"])
    check("not images", all(not survey.sampling_images([main, r]) for r in (cell(2651, 14.1), cell(2650, 0), cell(2652, 0), cell(2651, 0, 101), cell(2651, 0, None), cell(2651, 0, tech="NR"), cell(2651, -99), cell(2651, float("inf")), cell(2651, float("nan")))))
    check("image at both limits", survey.sampling_images([main, cell(2651.3, 14), cell(2619.3, 14)]) == {(2651.3, 100), (2619.3, 100)})


def tower_extensions():
    # Same tower as in test_cell_reader.c, different hopping fields after v1310.
    def read(end): return receiver.sib1_check.check("48400403000101092078213010828303c07004f71241" + end)
    for end, fields in (("c100", {}), ("e280", dict(nb="nb4")), ("d1a0", dict(intervalA=8)), ("c920", dict(intervalB=8)), ("c7d0", dict(offset=16)), ("fed7a0", dict(nb="nb4", intervalA=8, intervalB=8, offset=16))):
        o = read(end)
        check("v1320 " + end, o["valid_sib1"] and o["complete_with_zero_padding"] and o["release_11_to_13"]["freqHoppingParametersDL_r13"] == fields)
    o = read("c160")
    check("v1430 announced but not decoded", o["valid_sib1"] and not o["complete_with_zero_padding"] and o["unread_bits"] == "100000")
    check("v1430 announced: no clean end", not o["clean_end"])
    o = read("c101"); check("one padding bit set without v1430: clean end, but not valid by itself", o["clean_end"] and not o["valid_sib1"] and not o["complete_with_zero_padding"])
    check("v1430 with zero or one bit", all(len(read(end)["unread_bits"]) == n and not read(end)["valid_sib1"] for n, end in enumerate(("d9a5", "e7ea"))))


def restart():
    """the page after a restart: what the log still has is shown again, and only shown"""
    at = lambda q: receiver.utc(1893456000 + q); D = pathlib.Path(tempfile.mkdtemp()); log = D / "live.jsonl"
    cell = lambda q, f=1842.5, pci=7: dict(type="cell", tech="LTE", ts_utc=at(q), band="Band 3", fc_mhz=f, pci=pci, tier="MIB", bw_mhz=10, snr_db=3.5)
    sat = lambda q, f=1992.5: dict(type="sat_detection", ts_utc=at(q), fc_mhz=f, pci=5, mib_sigma=20.0, doppler_hz=10, drift_hz_s=-40, sib1=None)
    band = lambda q, k="2400-2484": dict(type="band", band=k, name=k, ts_utc=at(q), f0_mhz=2400.0, step_mhz=1.0, gain=60, avg_db=[float(q), 1.0], peak_db=[2.0, 2.0], ctl_db=None, lines=[], carriers=[], repeater_bands=[], control=False)
    L = [cell(1), sat(2), dict(type="sat_dwell", ts_utc=at(3), dwell=1, mode="blind", locked_hits=None, cells=0, span_s=4.0), band(4), band(5), dict(type="addon", ts_utc=at(6), source="x", title="Test", detail="", freq_mhz=None)]
    old = page.Store(log); [old.add(r) for r in L]; old.add(dict(type="health", ts_utc=at(7), state="receiving")); b = log.read_bytes()

    def again(**more):
        """start() as in live mode, without the threads that ask for orbital elements and for the stations of a network"""
        was = page.Sky.start, page.Network.start; page.Sky.start = page.Network.start = lambda s: None
        try: H, stop = page.start({**settings.DEFAULTS, "HTTP_PORT": 0, "DATA_DIR": str(D), **more})
        finally: page.Sky.start, page.Network.start = was
        stop.set(); H.server_close(); return H.app
    A = again(); S = A["store"].state()
    check("restart: cells, satellites, looks and bands are back, with their old times", (S["cell"], S["sat_detection"], S["sat_dwell"], S["bands"]) == ([L[0]], [L[1]], [L[2]], {"2400-2484": L[4]}) and A["store"].history("2400-2484") == [[r["ts_utc"], r["avg_db"]] for r in L[3:5]])
    check("restart: the tables have them as well", [q["looks"] for q in A["survey"].rows("towers")] == [1])
    check("restart: no state of the receiver is made up, and add-on records come from their own files", S["health"] is None and S["addon"] == [])
    check("restart: the log is not written", log.read_bytes() == b)
    A["store"].add(cell(9, pci=8)); check("restart: a new record goes on after the old ones, once", [r["pci"] for r in A["store"].state()["cell"]] == [7, 8] and log.read_bytes().count(b"\n") == b.count(b"\n") + 1)

    sent, was = [], page.federation.Reporter
    class Reporter:
        def __init__(s, *a): pass
        def add(s, r): sent.append(r)
    page.federation.Reporter = Reporter
    try: A = again(AGGREGATOR_URL="http://127.0.0.1:9")
    finally: page.federation.Reporter = was
    check("restart: nothing old is sent to a collector", A["store"].state()["cell"] and sent == []); A["store"].add(cell(10, pci=9)); check("control: a new record is", [r["pci"] for r in sent] == [9])

    log.write_bytes(b"".join(json.dumps(r).encode() + b"\n" for r in (cell(1), [1], dict(type="cell"), dict(cell(2), ts_utc="soon"), dict(type="other"), {k: v for k, v in band(3).items() if k != "avg_db"}, dict(band(3), avg_db=[]), dict(type="sat_detection", ts_utc=at(3)), dict(type="ble", ts_utc=at(3)), dict(type="sdars", ts_utc=at(3), carriers=5), cell(3, pci=8))) + b'{"type":"cell","tech":"LTE","ts_utc":"' + at(3).encode() + b'","fc_mhz":1842.5,"pci":11,"tier":"MIB","snr_db":NaN}\n' + b"\xff\n" + json.dumps(cell(4, pci=9)).encode()[:-9])
    A = again(); S = A["store"].state(); check("restart: damaged, NaN and incomplete lines are left out without breaking state or frames", S["bands"] == {} and S["sat_detection"] == [] and S["ble"] == S["sdars"] == [] and [r["pci"] for r in S["cell"]] == [7, 8] and [q["pci"] for q in A["survey"].rows("towers")] == [7, 8] and bool(json.dumps(S, allow_nan=False)) and bool(page.frame_render.scene(S, None, page.when(at(10)))))
    nan_ok = False
    try: A["store"].add(dict(cell(12, pci=12), snr_db=float("nan")))
    except ValueError: nan_ok = [r["pci"] for r in A["store"].state()["cell"]] == [7, 8]
    check("Store.add rejects NaN before mutating in-memory state", nan_ok)
    log.write_bytes(b"".join(json.dumps(r).encode() + b"\n" for r in (band(1, "1930-1990"), band(2), sat(3, 2687.5), sat(4), dict(type="sat_dwell", ts_utc=at(5), fc_mhz=2687.5, dwell=1, mode="blind", locked_hits=None, cells=0, span_s=4.0), dict(type="sdars", ts_utc=at(6), carriers=[]))))
    look = lambda A: (sorted(A["store"].state()["bands"]), [r["fc_mhz"] for r in A["store"].state()["sat_detection"]], len(A["store"].state()["sat_dwell"]), len(A["store"].state()["sdars"]))
    check("restart with another region and satellite frequency: only what still belongs there", look(again(REGION="EU", SAT_FREQ_MHZ=2687.5)) == (["2400-2484"], [2687.5], 1, 0) and look(again()) == (["1930-1990", "2400-2484"], [1992.5], 0, 1) and look(again(SAT_FREQS_MHZ="1992.5,2687.5"))[1:] == ([2687.5, 1992.5], 1, 1))

    (D / "live.jsonl.1").write_bytes(b"".join(json.dumps(cell(q, pci=q)).encode() + b"\n" for q in range(300))); log.write_bytes(json.dumps(cell(300, pci=300)).encode() + b"\n"); P = [r["pci"] for r in again()["store"].state()["cell"]]
    check("restart just after the log was changed: the older file comes first, and no more than usual", P == list(range(101, 301)))
    (D / "live.jsonl.1").write_bytes(json.dumps(cell(1, pci=1)).encode() + b"\n" + json.dumps(cell(2, pci=2)).encode()[:-6]); log.write_bytes(json.dumps(cell(3, pci=3)).encode() + b"\n" + json.dumps(cell(4, pci=4)).encode() + b"\n")
    check("restart: unterminated last line of .1 does not swallow first line of live.jsonl", [r["pci"] for r in again()["store"].state()["cell"]] == [1, 3, 4])
    (D / "live.jsonl.1").write_bytes(b"".join(json.dumps(cell(q, pci=q)).encode() + b"\n" for q in range(300))); log.write_bytes(json.dumps(cell(300, pci=300)).encode() + b"\n")
    tail, page.Store.TAIL = getattr(page.Store, "TAIL", None), 1000; P = [r["pci"] for r in again()["store"].state()["cell"]]; page.Store.TAIL = tail
    check("restart with a long log: only its end is read, from a whole line on", 0 < len(P) < 10 and P == list(range(301 - len(P), 301)))
    # 32-char ISO-8601 +00:00 timestamp in addon follow() stays valid for frame_render
    adir = D / "addons"; adir.mkdir(); (adir / "iso.jsonl").write_text('{"ts_utc":"2030-01-01T00:00:00.123456+00:00","title":"Iso","value":"-90 dBm","tier":"carrier","freq_mhz":433.92}\n{"ts_utc":"not-a-time","title":"Bad"}\n', encoding="utf-8")
    seen_iso = []; st_iso = threading.Event()
    class _IsoSink:
        add = staticmethod(seen_iso.append)
    tf = threading.Thread(target=page.follow, args=(_IsoSink(), dict(DATA_DIR=str(D), ADDONS="iso"), st_iso), daemon=True); tf.start()
    for _ in range(40):
        if seen_iso: break
        time.sleep(.1)
    st_iso.set(); tf.join(3)
    check("addon follow normalizes 32-char UTC timestamps and drops invalid times", len(seen_iso) == 1 and seen_iso[0]["ts_utc"] == "2030-01-01T00:00:00.123Z" and bool(page.frame_render.scene(dict(old.state(), addon=seen_iso), None, page.when("2030-01-01T00:00:30Z"))))
    # out-of-order Survey pass bridging, newer-metadata preservation, non-finite rejection, and offline export_survey ordering/state handling
    s_oo = survey.Survey()
    sp = lambda q: dict(type="sat_detection", ts_utc=at(q), pci=5, mib_sigma=20.0, fc_mhz=1992.5, match=dict(name="STARLINK-9", norad=9, tier=page.attribution.MOVING, el=30.0))
    for r in (sp(1200), sp(0), sp(400), sp(800)): s_oo.add(r)
    for r in (dict(cell(20, pci=15), band="Band 3", bw_mhz=15), dict(cell(10, pci=15), band=None, bw_mhz=5)): s_oo.add(r)
    bad_nf = 0
    for r in (dict(cell(1, pci=20), fc_mhz="nan"), dict(cell(1, pci=21), fc_mhz=float("inf")), dict(cell(1, pci=22), bw_mhz=True)):
        try: s_oo.add(r)
        except ValueError: bad_nf += 1
    check("survey: out-of-order records bridge passes, keep newer tower metadata, and refuse non-finite/bool fields", len(s_oo.rows("passes")) == 1 and s_oo.rows("passes")[0]["decodes"] == 4 and [(q["band"], q["bandwidth_mhz"]) for q in s_oo.rows("towers")] == [("Band 3", 15)] and bad_nf == 3 and bool(survey.dump("towers", s_oo.rows("towers"), "json")))
    (D / "exp.jsonl.1").write_text("\n".join(json.dumps(r) for r in (sp(0), sp(400), sp(800), dict(cell(10, pci=15), band="Old"))) + "\n", encoding="utf-8")
    (D / "exp.jsonl").write_text("\n".join(json.dumps(r) for r in (sp(1200), dict(cell(20, pci=15), band="New"), dict(type="sat_dwell", ts_utc=at(25), fc_mhz=2112.5), dict(cell(26, f=2112.5, pci=33)))) + "\n", encoding="utf-8")
    (D / "broken_state.json").write_text('{"sat_detection":[],"cell":null,"mode":"demo","sat_mhz":2112.5}', encoding="utf-8")
    ep = subprocess.run([sys.executable, str(R / "scripts/export_survey.py"), "passes", "--json", str(D / "exp.jsonl"), str(D / "exp.jsonl.1")], capture_output=True, text=True)
    et = subprocess.run([sys.executable, str(R / "scripts/export_survey.py"), "towers", "--json", str(D / "exp.jsonl"), str(D / "exp.jsonl.1")], capture_output=True, text=True)
    eb = subprocess.run([sys.executable, str(R / "scripts/export_survey.py"), "towers", "--json", str(D / "broken_state.json")], capture_output=True, text=True)
    check("export_survey: rotated files ordered oldest-first, sat_dwell filters satellite channel, malformed /api/state does not crash", ep.returncode == 0 and len(json.loads(ep.stdout)["passes"]) == 1 and et.returncode == 0 and [(q["pci"], q["band"]) for q in json.loads(et.stdout)["towers"]] == [(15, "New")] and eb.returncode == 0 and json.loads(eb.stdout) == {"mode": "demo", "towers": []})
    check("UI_REV hashes all static UI assets, not only app.js", page.UI_REV == hashlib.sha256(b"".join((R / "observatory/static" / n).read_bytes() for n in sorted(set(page.STATIC.values())))).hexdigest()[:12])
    # SKIP_BANDS + pass-aware survey deferral & starvation guard
    check("settings.BAND_KEYS matches decoders/bands.BANDS", set(settings.BAND_KEYS) == set(bands.BANDS))
    log.write_bytes(b"".join(json.dumps(r).encode() + b"\n" for r in (band(1, "2400-2484"), band(2, "5745-5825"))))
    A_skip = again(SKIP_BANDS="5745-5825")
    A_all = again(SKIP_BANDS="")
    bad_skip = 0
    for bad_v in ("9999-9999", ",", "5745-5825,", "5745-5825,bogus"):
        try: settings.load({"SKIP_BANDS": bad_v}, root=D)
        except SystemExit: bad_skip += 1
    (D / "config.json").write_text('{"SKIP_BANDS": true}', encoding="utf-8")
    try: settings.load({}, root=D)
    except SystemExit: bad_skip += 1
    (D / "config.json").unlink()
    swept, looked, took, clock = [], [], [], types.SimpleNamespace(t=1e6); clock.monotonic = clock.time = lambda: clock.t; real_time = receiver.time
    def spend(seconds): clock.t += seconds                                 # what each thing takes on a real ESP32-S3
    orig_measure, orig_tower, orig_record, orig_tool = bands.measure, receiver.Receiver.tower, receiver.Receiver.record, receiver.tool
    class _FakeB:
        chip, switch, fsid = "esp32c6", True, "FSID chip=esp32c6"
        def temp(self): return 40.0
        def audit(self): return dict(rx_only=1, boot_cal_tones=57, after_boot_blocked=0)
    try:
        receiver.time = clock
        bands.measure = lambda b, key, ant: (swept.append((clock.t, key)), spend(1), {k: v for k, v in band(3, key).items() if k != "ts_utc"})[2]
        receiver.Receiver.tower = lambda self, n, lo: (looked.append(lo), spend(5.5), (str(D / "dummy.bin"), 1893456000.0))[2]
        receiver.Receiver.record = lambda self, name, frames, lo, bw=14, gain=75: (spend(2.5), (str(D / "dummy.bin"), 1893456000.0))[1]
        receiver.tool = lambda *a, **kw: (time.sleep(.02), {"cells": [], "channel": 37, "listen_ms": 0, "sync": 0, "crc_ok": 0, "types": {}, "companies": [], "services": []})[1]
        cfg_s = settings.load({"DATA_DIR": str(D), "SKIP_BANDS": "5745-5825"}, root=D)
        ord_s = receiver.Orders(cfg_s["REGION"], cfg_s["SAT_FREQ_MHZ"], receiver.skip_set(cfg_s))
        rec_s = receiver.Receiver(cfg_s, lambda r: None, ord_s, threading.Event())
        rec_s.b = _FakeB(); rec_s.suit("esp32c6"); rec_s.hot, rec_s.ppm, rec_s.vital = 65.0, 0.0, dict(die_temp_c=40.0)
        rec_s.homes, rec_s.steps = [1936], rec_s.survey()
        def turn(heard=True):
            """a look at satellites, long enough for the decoder, and then the others have their turn -> the bands that were swept"""
            n = len(swept); spend(8.2); rec_s.finish(); rec_s.heard_t = clock.t if heard else -1e9; a = clock.t; rec_s.others(); took.append(clock.t - a); return {k for _, k in swept[n:]}
        r1, r2 = turn(), turn(); n, begun = len(took), clock.t; deadline = time.time() + 60
        while clock.t < begun + 1800 and time.time() < deadline: turn()      # half an hour with a satellite in every look
        share, longest, first = sum(took[n:]) / (clock.t - begun), max(took[n:]), begun
        ord_s.focus("2320-2345"); focused = turn(); ord_s.focus("auto"); quiet = set().union(*(turn(heard=False) for _ in range(4)))
    finally:
        bands.measure, receiver.Receiver.tower, receiver.Receiver.record, receiver.tool, receiver.time = orig_measure, orig_tower, orig_record, orig_tool, real_time
    every = {k for k in bands.heard_by("esp32c6", "US") if k != "5745-5825"}; seen_at = {k: [t for t, q in swept if q == k and t >= first] for k in every}; waited = max(b - a for v in seen_at.values() for a, b in zip([first, *v], v))
    check("SKIP_BANDS drops skipped band from Orders, Store.load and Receiver.survey and refuses invalid values",
          "5745-5825" not in A_skip["orders"].BANDS and "5745-5825" in A_all["orders"].BANDS
          and sorted(A_skip["store"].state()["bands"]) == ["2400-2484"] and sorted(A_all["store"].state()["bands"]) == ["2400-2484", "5745-5825"]
          and "5745-5825" not in {k for _, k in swept} and bad_skip == 5)
    check("while satellites are heard: the first two surveys are complete, then one thing at a time, in an eighth of the time at most, and every band is still swept every 5 minutes (%.0f %% of the time, longest wait for a band %.0f s, for satellites %.1f s)" % (100 * share, waited, longest),
          r1 | r2 == every and not r1 & r2 and .08 < share <= 1 / 8 and waited < 300 and longest < 6)
    check("a band that somebody chooses is swept at once, and without satellites four looks are enough for all bands", "2320-2345" in focused and quiet == every)
    check("every second look at towers is at a known one", [lo == 1936 for lo in looked[:9]] == [True, False] * 4 + [True])
    K = page.Store(); T9 = time.time(); K.add(dict(type="sat_detection", ts_utc=receiver.utc(T9 - 540), pci=5, mib_sigma=20.0, fc_mhz=1992.5, match=dict(name="STARLINK-9", norad=9, tier=page.attribution.MOVING, el=30.0, why="")))
    for i in range(400): K.add(dict(type="sat_detection", ts_utc=receiver.utc(T9 - 500 + i), pci=i, mib_sigma=10.0, fc_mhz=1992.5, sib1=None))
    check("a satellite that was heard 9 minutes ago keeps its name after 400 newer detections. A page gets the newest 300, and that satellite, because it counts those of the last hour", "STARLINK-9" in page.Sky(cfg_s, K, False, threading.Event()).heard(T9)[0] and [q["pci"] for q in K.state(page.Store.PAGE)["sat_detection"]] == [5, *range(100, 400)] and len(K.state()["sat_detection"]) == 401)

    log.unlink(); (D / "live.jsonl.1").unlink(); check("control: without a log the page starts empty", again()["store"].state()["cell"] == []); shutil.rmtree(D)

    F = lambda now: page.frame_render.scene(dict(old.state(), sat_detection=[], cell=[], addon=[]), None, now); t = page.when(L[4]["ts_utc"]); T = [page.frame_render.sweep_age(F(t + q)["bands"], t + q) for q in (60, 600, 601, 7300)]
    check("a sweep older than 10 minutes is not called the last one: its age stands there", T == ["last sweep", "last sweep", "up to 10 min old", "up to 2 h old"])


tower_images()
def station_records():
    """records.py: a satellite that was heard two days ago is not new, one of today is; the strongest is a proven one; and the map of the window counts satellites, not beams. All of it survives a restart. Hours from the log of an older version are not compared: its looks were longer"""
    low, high = ([dict(looks=100, hits=n + k % 3) for k in range(14)] for n in (20, 40)); T = 1893456000.0 + 5 * 86400; f = pathlib.Path(tempfile.mkdtemp()) / "records.json"; R = records.Records(f, {1992.5}, lambda t: [("STARLINK-1", 45.0, 181.0), ("STARLINK-2", 12.0, 359.9)]); now = time.time; k = 0

    def look(t, *cells):
        nonlocal k; k += 1; R.add(dict(type="sat_dwell", ts_utc=receiver.utc(t), dwell=k))
        for name, tier, sigma, pci in cells: R.add(dict(type="sat_detection", ts_utc=receiver.utc(t + 1), dwell=k, fc_mhz=1992.5, pci=pci, mib_sigma=sigma, pbch=100, sib1=dict(enb_id=1) if name else None, match=dict(name=name, tier=tier, el=45.0) if name else None))
    look(T - 2 * 86400, ("STARLINK-1", attribution.MOVING, 30.0, 1)); look(T - 60, ("STARLINK-1", attribution.MOVING, 40.0, 1), ("STARLINK-1", attribution.MOVING, 35.0, 2), (None, None, 20.0, 3)); look(T - 20, ("STARLINK-2", attribution.PASS, 60.0, 4))
    for r in (dict(type="cell", tier="MIB", fc_mhz=1992.5, pci=9), dict(type="cell", tier="SSS", fc_mhz=2140.0, pci=9), dict(type="cell", tier="MIB", fc_mhz=2140.0, pci=10), dict(type="cell_sib1", fc_mhz=2140.0, pci=10, plmns=["310-260"])): R.add(dict(r, ts_utc=receiver.utc(T - 10), tech="LTE"))
    P = R.page(T, ["STARLINK-1", "STARLINK-3"]); south, north = (P["window"]["d2c"][records.field(*q)] for q in ((45, 181), (12, 359.9))); time.time = lambda: T
    try: R.save(); again = records.Records(f, {1992.5}); R.moved(T); moved = records.Records(f, {1992.5}).page(T)
    finally: time.time = now
    check("records: what is new, the first and the strongest, the last day by the hour, and the map of the window, for this user only and over a restart. An antenna that was moved starts a new map and keeps the old one", [c[0] for c in P["craft"]] == ["STARLINK-2"] and P["first"] == dict(t=T - 2 * 86400 + 1, name="STARLINK-1") and (P["best"]["name"], P["best"]["t"]) == ("STARLINK-1", T - 59) and (P["read"], P["fleet"]) == (1, 2) and [m[0] for m in P["masts"]] == ["LTE 2140 10"] and P["masts"][0][3] == "310-260"
          and [P["days"][0][q] for q in ("looks", "hits", "cells", "broadcasts", "satellites", "proven")] == [2, 2, 4, 3, 2, 1] and P["days"][1]["looks"] == 0 and P["better"] is None and (south, north) == ([3, 2], [3, 1]) and f.stat().st_mode & 0o777 == 0o600 and (again.d, again.fresh) == ({**R.d, "window": P["window"], "before": None}, False)
          and moved["window"] == dict(since=T, d2c={}, gnss={}) and moved["before"]["d2c"] == P["window"]["d2c"] and (f.write_text("{"), records.Records(f).fresh)[1]
          and [records.better(new, was) for new, was in ((low, high), (high, low), (high, high), (low, [dict(h, log=True) for h in high]))] == [-1, 1, 0, None])


tower_extensions()
restart()
def records_damaged():
    """records.py: a file that parses but has damaged entries loses only those, the file as it was stays next to it, and it is not fresh, because the log must not be counted twice. A save that fails stays pending, and saves at the same time all land (PR #44)"""
    d = pathlib.Path(tempfile.mkdtemp()); f = d / "records.json"; T = time.time() // 3600 * 3600; h = str(int(T // 3600)); row = [T, T, 1, 5, 1.0]; mast = [T, T, None, None]
    f.write_text(json.dumps(dict(v=1, first=dict(t=T, name="STARLINK-1"), best="strong", craft={"STARLINK-1": [T, T, 3, 5, 12.5], "SHORT": [1], "NAN": [T - 2 * 86400, T - 2 * 86400, 1, 5, float("nan")], "HUGE": [10 ** 400, *row[1:]]},
                                masts={"LTE 2140.5 10": [T, T, "310-260", -3.0], "5G NR 2140 7": mast, "LTE broken": mast, "LTE abc 10": mast, "LTE 2140 x": mast, "LTE 2140 " + "9" * 5000: mast, "LTE " + "9" * 400 + " 10": mast}, hours={h: dict(looks=10, hits=2, cells=3, broadcasts=1, craft={"STARLINK-1": 5}, sxm=True), "junk": [], "--5": {}, "\u00b2": {}},
                                window=dict(since=T, d2c={"10": [3, 1], "999": [1, 1], "x": [1, 1], "\u00b2": [1, 1]}, gnss="no"), before=[], extra=dict(doppler=1)))); was = f.read_text(); f.chmod(0o644); os.utime(f, (T, T)); aside = lambda: {q.name: q.read_text() for q in d.glob("records.old.*")}; name = lambda t: time.strftime("records.old.%Y%m%d-%H%M%S.json", time.gmtime(t))
    R = records.Records(f, {1992.5}); P = R.page(T); R.add(dict(type="sat_dwell", ts_utc=receiver.utc(T + 60), dwell=1))
    check("records: damaged entries are left out, nothing crashes, and the log is not counted twice", not R.fresh and sorted(R.d["craft"]) == ["NAN", "STARLINK-1"] and R.d["craft"]["NAN"][4] is None and sorted(R.d["masts"]) == ["5G NR 2140 7", "LTE 2140.5 10"] and R.d["best"] is None and R.d["before"] is None and "extra" not in R.d
          and R.d["window"] == dict(since=T, d2c={"10": [3, 1]}, gnss={}) and [c[0] for c in P["craft"]] == ["STARLINK-1"] and list(R.d["hours"]) == [h] and R.d["hours"][h]["looks"] == 11)
    records.Records(f); once = aside(); mode = (d / name(T)).stat().st_mode & 0o777; f.write_text("{"); os.utime(f, (T + 60, T + 60)); torn = records.Records(f).fresh; os.utime(f, (T + 120, T + 120)); goal = d / "goal"; goal.write_text("not touched"); (d / name(T + 120)).symlink_to(goal); records.Records(f); f.write_text('{"v": true}'); os.utime(f, (T + 180, T + 180)); odd = records.Records(f).fresh
    check("records: the file as it was stays, for this user only, once and not again at the next start. A second damage does not take its place, and no link is followed", once == {name(T): was} and mode == 0o600 and torn and odd and aside() == {name(T): was, name(T + 60): "{", name(T + 120): "not touched", name(T + 180): '{"v": true}'} and goal.read_text() == "not touched"); [q.unlink() for q in (*d.glob("records.old.*"), goal)]
    R.path = d / "no-such-folder" / "records.json"; R.keep(); pending = R.changed; R.path = f; R.save(); again = records.Records(f, {1992.5}); errors = []

    def often():
        for _ in range(5):
            R.changed = True
            try: R.save()
            except OSError as e: errors.append(e)
    Q = [threading.Thread(target=often) for _ in range(8)]; [q.start() for q in Q]; [q.join() for q in Q]
    check("records: a save that failed stays pending and lands the next time, a whole file is read as it was written, and eight threads that save at once do not disturb each other", pending and not R.changed and again.d == R.d and not again.fresh and not errors and json.loads(f.read_text()) == R.d and [q.name for q in d.iterdir()] == ["records.json"])


station_records()
records_damaged()


def refused(f, *a):
    try: f(*a); return False
    except (schema.Invalid, SystemExit, ValueError, TypeError): return True


calls = []; connect = socket.socket.connect; socket.socket.connect = lambda s, a: (calls.append(a), connect(s, a))[1]
try:
    with tempfile.TemporaryDirectory() as d:
        # 1. default: nothing leaves
        def ask(port, method, path, body=None, **h):
            c = http.client.HTTPConnection("127.0.0.1", port, timeout=10); c.request(method, path, body, h); r = c.getresponse(); b = r.read(); c.close(); return r.status, json.loads(b) if b[:1] in b"{[" else b
        cfg = settings.load({"HTTP_PORT": "0", "DATA_DIR": d}, root=pathlib.Path(d)); check("AGGREGATOR_URL and NETWORK_VIEW_URL are empty by default", cfg["AGGREGATOR_URL"] == cfg["NETWORK_VIEW_URL"] == "" and cfg["SHARE_LOCATION_PRECISION"] == "grid")
        H, stop = page.start(cfg, demo=True, period=.2); time.sleep(3); check("no outgoing connection, no reporter, no key file while it is off", calls == [] and H.app["reporter"] is None and H.app["network"] is None and not (pathlib.Path(d) / "station_key").exists()); threading.Thread(target=H.serve_forever, daemon=True).start(); port = H.server_address[1]
        # 2. the page
        for p in ("/", "/app.js", "/sky3d.js", "/three.min.js", "/styles.css", "/api/state", "/api/sky", "/api/stations", "/api/history?band=2400-2484"): s, b = ask(port, "GET", p); check("GET %s" % p, s == 200 and len(b) > 0)
        z = http.client.HTTPConnection("127.0.0.1", port, timeout=10); z.request("GET", "/three.min.js", headers={"Accept-Encoding": "gzip, deflate"}); r = z.getresponse(); b = r.read(); z.close(); whole = (R / "observatory/static/three.min.js").read_bytes()
        check("a browser gets a large answer compressed, a program that does not ask for that gets it as it is", r.getheader("Content-Encoding") == "gzip" and len(b) < len(whole) / 2 and gzip.decompress(b) == whole == ask(port, "GET", "/three.min.js")[1])
        s, S = ask(port, "GET", "/api/state"); check("demo state: satellites, bands, cells, receive only", S["mode"] == "demo" and S["rx_only"] and len({r["sib1"]["enb_id"] for r in S["sat_detection"] if r["sib1"]}) == 2 and len(S["bands"]) == 7 and S["cell"] and S["health"]["tx_audit"]["after_boot_blocked"] == 0)
        s, K = ask(port, "GET", "/api/sky"); check("demo sky: heard satellites are above the horizon", sum(c["heard"] is not None and c["heard"]["tier"] == "decoded" for c in K["up"]) == 2)
        # 2''. towers and passes as files: the same table as CSV and as JSON, exactly the documented columns, nothing that tells where the antenna is, no formula for a spreadsheet, and nothing at all when nothing was heard
        def saved(path):
            """-> status, kind, name of the file, content"""
            c = http.client.HTTPConnection("127.0.0.1", port, timeout=10); c.request("GET", path); r = c.getresponse(); b = r.read().decode(); c.close(); return r.status, r.getheader("Content-Type"), r.getheader("Content-Disposition"), b
        grid_of = lambda text: list(csv.reader(io.StringIO(text))); plain = lambda q: ["" if v is None else " ".join(v) if isinstance(v, list) else str(v) for v in q.values()]; E = {}
        for k in survey.TABLES:
            a, b = saved("/api/export/%s.csv" % k), saved("/api/export/%s.json" % k); E[k] = json.loads(b[3])[k]; T = grid_of(a[3]); t = a[3] + b[3]
            check("export, %s: CSV and JSON hold the same table, as files of a demo, and no place, area code, cell number, Doppler or exact time" % k, a[:3] == (200, "text/csv; charset=utf-8", 'attachment; filename="%s-demo.csv"' % k) and b[:3] == (200, "application/json", 'attachment; filename="%s-demo.json"' % k)
                  and json.loads(b[3])["mode"] == "demo" and T == [list(survey.TABLES[k]), *map(plain, E[k])] and all(tuple(q) == survey.TABLES[k] and all(re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d0Z", v) for v in list(q.values())[-2:]) for q in E[k]) and not re.search(r"tac|cell_id|enb|0109207|15f97|doppler_hz|delay|drift|frame|51\.5|0\.13|port|/dev", t))
        check("export: the tower, the 5G cell and both satellites of the demo are in it", [(q["tech"], q["freq_mhz"], q["pci"], q["decoded"], q["plmns"], q["network"]) for q in E["towers"]] == [("5G NR", 1947.85, 123, "sync", [], None), ("LTE", 2142.0, 150, "SIB1", ["001-01"], "Test network")] and [(q["satellite"], q["proof"]) for q in E["passes"]] == [("DEMOSAT-90007", "doppler_consistent"), ("DEMOSAT-90031", "doppler_consistent")])
        V = survey.Survey(); at = lambda s: receiver.utc(1893456000 + s); tower = dict(type="cell", tech="LTE", ts_utc=at(0), band="=1+1", fc_mhz=1842.5, pci=7, tier="MIB", bw_mhz=10, snr_db=-3.5); sat = lambda s, tier, **k: dict(type="sat_detection", ts_utc=at(s), pci=s % 7, mib_sigma=20.0 + s / 1000, fc_mhz=1992.5, sib1=dict(plmns=["@SUM(1)"], enb_id=4242, tac=1), match=dict(name="STARLINK-7", norad=7, tier=tier, el=33.3), **k)
        L = [tower, {**tower, "snr_db": -99.0, "tier": "SYNC", "bw_mhz": None}, dict(type="cell_sib1", ts_utc=at(700), fc_mhz=1842.5, pci=7, plmns=["-1", "505-01"], tac=4660, cell_id_hex="0x0109207"), sat(0, attribution.PASS), sat(100, attribution.MOVING), sat(701, attribution.PASS), {**sat(50, "x"), "match": None}, {**tower, "fc_mhz": 1992.4, "pci": 9}]; [V.add(r) for r in L]; T, P = (grid_of(survey.dump(k, V.rows(k), "csv"))[1:] for k in survey.TABLES)
        check("export: a text that a spreadsheet would run is made harmless, a level below zero stays a number, a pass ends after ten minutes of silence, and LTE on the satellite frequency is not called a tower", T == [["LTE", "1842.5", "'=1+1", "7", "SIB1", "'-1 505-01", "Telstra", "10", "-3.5", "2", "2030-01-01T00:00Z", "2030-01-01T00:10Z"]] and [(q[2], q[4], *q[6:8], *q[-2:]) for q in P] == [("doppler_consistent", "'@SUM(1)", "2", "2", "2030-01-01T00:00Z", "2030-01-01T00:00Z"), ("pass_time_consistent", "'@SUM(1)", "1", "1", "2030-01-01T00:10Z", "2030-01-01T00:10Z")] and [survey.cell(c + "x") for c in "=+-@\t\r\nx"] == ["'" + c + "x" for c in "=+-@\t\r\n"] + ["xx"])
        f, old = (pathlib.Path(d) / n for n in ("log.jsonl", "log.jsonl.1")); lines = lambda L: "".join(json.dumps(r) + "\n" for r in L); old.write_text(lines(L[:5])); f.write_text(lines(L[5:]) + '{"type":"cell","ts\n' + json.dumps({**tower, "fc_mhz": "x"}) + "\n[]\n"); cli = lambda *a: subprocess.run([sys.executable, str(R / "scripts/export_survey.py"), *a], capture_output=True, text=True); a = [cli(k, str(f), str(old), *j) for k in survey.TABLES for j in ((), ("--json",))]; none = cli("towers", str(f) + "x")
        check("export: the script makes the same tables from a log, the newer file first as the shell lists them, and says how many lines were damaged, or that there is no such file", [q.stdout.replace("\r\n", "\n") for q in a] == [survey.dump(k, V.rows(k), j).replace("\r\n", "\n") for k in survey.TABLES for j in ("csv", "json")] and all(q.returncode == 0 and q.stderr == "3 damaged lines skipped\n" for q in a) and (none.returncode, none.stdout, none.stderr) == (1, "", "%sx: No such file or directory\n" % f)); f.unlink(); old.unlink()
        check("export, control: nothing heard, nothing in it", all(survey.Survey().rows(k) == [] and survey.dump(k, [], "csv") == ",".join(survey.TABLES[k]) + "\r\n" and json.loads(survey.dump(k, [], "json")) == {"mode": "live", k: []} for k in survey.TABLES))
        # one line to update, one for the service, and no pyserial. All programs in this folder are stand-ins, the decoders, too: a dry run may only ask systemctl what the service starts, and that Python for pyserial
        b = pathlib.Path(d) / "bin"; called = b / "called"; note = 'echo "$0 $*" >> "%s"' % called; new, old = "new/python3", "old/python3"
        for n, does in {"sudo": note, "git": note, "make": note, "systemctl": '[ "$1" = cat ] || echo "$SERVICE"; [ -n "$SERVICE" ]', new: "exit 0", old: "exit 1", **dict.fromkeys(("c6_live_det", "c6_band_det", "nr_sync", "tower_sib1"), note)}.items(): f = b / n; f.parent.mkdir(parents=True, exist_ok=True); f.write_text("#!/bin/sh\n%s\n" % does); f.chmod(0o755)
        def script(name, *a, service=""): q = subprocess.run([str(R / "scripts" / name), *a], capture_output=True, text=True, env={**os.environ, "PATH": "%s:%s" % (b, os.environ["PATH"]), "SERVICE": service}); return q.returncode, q.stdout.splitlines()
        options, start = " --host 0.0.0.0 --port 9000 --share-listentospace-public --share-coarse-grid FM18 --share-reception-history --share-gnss-satellites --share-siriusxm", "ExecStart=%s/.venv/bin/python3 -u %s/observatory/server.py" % (R, R); (rc, unit), (_, bare) = ((c, [l.replace('"', "").replace("%%", "%") for l in T]) for c, T in (script("install-service.sh", "--print", *o.split()) for o in (options, "")))      # quotes and %%: this folder may have a space or a % in its name
        check("service: the Python of .venv, the group that may use the port, back again after 5 s; it opens and shares only what was asked for, and a mistyped option is refused", rc == 0 and {start + options, "WorkingDirectory=%s" % R, "SupplementaryGroups=dialout", "Restart=always", "RestartSec=5"} <= set(unit) and start in bare and script("install-service.sh", "--prnt") == (2, []) and script("install-service.sh", "--print", "--preview-listentospace-public")[0] == 0)
        U = [script("update.sh", "--dry-run", service="{ path=%s ; argv[]=%s%s ; ignore_errors=no ; }" % (s[0], " ".join(s), options) if s else "") for s in ((), (str(b / new), "-u", "%s/observatory/server.py" % R), (str(b / new), "observatory/server.py"), ("/opt/start.sh",), (str(b / old), "-u", "%s/observatory/server.py" % R), (str(b / new), "/opt/observatory/server.py"))]; again, anew = "+ sudo systemctl restart space-observatory", "  scripts/install-service.sh" + options
        check("update, dry run: download and decoders; then the line to start with, or the restart, or for a service with a Python without pyserial, or of another folder, the line that makes it anew. Nothing was run", all({"+ git pull --ff-only", "+ make -C decoders"} <= set(o) for _, o in U) and '  cd "%s" && .venv/bin/python3 observatory/server.py' % R in U[0][1] and [(c, again in o, o[-1] == anew) for c, o in U] == [(0, False, False)] + 3 * [(0, True, False)] + 2 * [(1, False, True)] and not called.exists())
        svc_nl = [script("install-service.sh", "--print", *a)[0] for a in (("--host", "127.0.0.1\nUser=root"), ("--user", "bad user"), ("--user", "root\r"), ("--venv", "/tmp/a\nb"))]
        rc_q, unit_q = script("install-service.sh", "--print", "--venv", "/tmp/o'brien 100% \"v\"")
        exec_q = next((l for l in unit_q if l.startswith("ExecStart=")), "")
        u_wrap = script("update.sh", "--dry-run", service="{ path=%s ; argv[]=%s /opt/custom_wrapper.py ; ignore_errors=no ; }" % (b / old, b / old))
        u_qok = script("update.sh", "--dry-run", service='{ path=%s ; argv[]=%s -u "%s/observatory/server.py"%s ; ignore_errors=no ; }' % (b / new, b / new, R, options))
        u_qbad = script("update.sh", "--dry-run", service='{ path=%s ; argv[]=%s -u "/other dir/observatory/server.py"%s ; ignore_errors=no ; }' % (b / new, b / new, options))
        rc_bld = subprocess.run(["sh", str(R / "firmware/build.sh"), "esp32c3"], capture_output=True, text=True).returncode
        rc_tr = [subprocess.run(["sh", str(R / "scripts/test_repo.sh"), *a], capture_output=True, text=True).returncode for a in (("--word",), ("--words",))]
        rc_rel = subprocess.run(["sh", str(R / "scripts/release.sh"), "v1.2.3\nevil", str(R / "README.md"), "--dry-run"], capture_output=True, text=True).returncode
        cb_spec = importlib.util.spec_from_file_location("check_board", R / "scripts/check_board.py"); check_board = importlib.util.module_from_spec(cb_spec); cb_spec.loader.exec_module(check_board)
        class _FakeBoard:
            p = type("P", (), {"write": lambda self, b: None})()
            def __init__(self, ant_reply): self._ant = ant_reply
            def ask(self, cmd, want, timeout=2.0):
                if cmd.startswith("SYNC "): return cmd
                return {"INFO": "C6SDR", "FSID": "FSID chip=esp32c6 has_rf_switch=0", "VERSION?": 'VERSION {"revision":"3ab3b65b-dirty","build_timestamp":"2026"}', "TXAUDIT": "TXAUDIT rx_only=1 boot_cal_tones=57 after_boot_blocked=0", "TEMP": "TEMP 60.0", "P3ID 0": "P3ID rx_only=1", "ANT 2": self._ant}.get(cmd)
        cb_ok = {n: (lvl, txt) for lvl, n, txt in check_board.check(_FakeBoard("ERR no_rf_switch"))}
        cb_bad = {n: (lvl, txt) for lvl, n, txt in check_board.check(_FakeBoard(None))}
        check("ops scripts: unit injection/escaping, update.sh custom wrapper & quoted paths, CLI arg guards, and check_board C6 65 C + FAIL wording",
              svc_nl == [2, 2, 2, 2] and rc_q == 0 and '"/tmp/o\'brien 100%% \\"v\\"/bin/python3"' in exec_q
              and u_wrap[0] == 0 and again in u_wrap[1] and u_qok[0] == 0 and again in u_qok[1] and u_qbad[0] == 1 and u_qbad[1][-1] == anew
              and rc_bld == 2 and rc_tr == [2, 2] and rc_rel == 1
              and check_board.CHIPS["esp32c6"][1] == 65.0 and cb_ok["TEMP"][0] == "PASS" and cb_ok["no switch"][0] == "PASS" and "fixed antenna" in cb_ok["no switch"][1]
              and cb_bad["no switch"] == ("FAIL", "no answer"))
        said, serial, dec = [], sys.modules.get("serial"), receiver.DEC; receiver.DEC = b
        try:
            for sys.modules["serial"] in (None, types.ModuleType("serial")): end = threading.Event(); receiver.Receiver(settings.load({"DATA_DIR": d}, root=pathlib.Path(d)), lambda r: (said.append(r), end.set()), stop=end).run()      # not installed; and the other package of that name
        finally: receiver.DEC = dec; sys.modules.pop("serial"); serial and sys.modules.update(serial=serial)
        check("without pyserial, or with the package serial, which is another one, the receiver does not end, and the page says what to do", len(said) == 2 and all(q["state"] == "no board" and all(w in q["what"] for w in ("pyserial is missing", "scripts/update.sh", ".venv/bin/python3 observatory/server.py")) for q in said))
        said, tries, board, end = [], [], receiver.Board, threading.Event(); end.wait = lambda s: end.is_set()      # no pause between two tries
        def broken(port): tries.append(port); raise KeyError("good")
        receiver.Board, receiver.DEC = broken, b
        try:
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()) as told: receiver.Receiver(settings.load({"DATA_DIR": d}, root=pathlib.Path(d)), lambda r: (said.append(r), len(said) > 1 and end.set()), stop=end).run()
        finally: receiver.Board, receiver.DEC = board, dec
        check("an error that nobody expected does not end the receiver without a word: the page hears of it, the terminal gets the details, and the next try follows", len(tries) == 2 and [(q["state"], q["error"]) for q in said] == [("error", "KeyError: 'good'")] * 2 and "good" not in said[0]["what"] and "Traceback" in told.getvalue())
        check("a foreign host name is refused", all(ask(port, "GET", "/api/state", Host=h)[0] == 421 for h in ("evil.example", "a@127.0.0.1", "127.0.0.1.evil.example", "localhost.evil.example"))); J = {"Content-Type": "application/json"}
        check("order: listen to a band", ask(port, "POST", "/api/rx/focus", '{"band":"2320-2345"}', **J)[0] == 200 and ask(port, "GET", "/api/state")[1]["focus"] == "2320-2345"); check("orders outside the list are refused", [ask(port, "POST", p, b, **J)[0] for p, b in (("/api/rx/focus", '{"band":"915"}'), ("/api/tx/send", "{}"), ("/api/rx/pause", '{"paused":1}'))] == [400, 404, 404])
        check("order with charset parameter accepted, NaN rejected", ask(port, "POST", "/api/rx/focus", '{"band":"auto"}', **{"Content-Type": "application/json; charset=utf-8"})[0] == 200 and ask(port, "POST", "/api/rx/focus", '{"band":NaN}', **J)[0] == 400)
        raw_s = socket.create_connection(("127.0.0.1", port), timeout=5); raw_s.sendall(b"POST /api/rx/focus HTTP/1.1\r\nHost: 127.0.0.1\r\nContent-Type: application/json\r\nContent-Length: 15\r\nContent-Length: 15\r\n\r\n{\"band\":\"auto\"}"); dup_cl = raw_s.recv(64); raw_s.close(); check("duplicate Content-Length on observatory refused", b"400" in dup_cl)
        check("orders from another web page are refused", ask(port, "POST", "/api/rx/focus", '{"band":"auto"}', Origin="http://evil.example", **J)[0] == 403 and ask(port, "POST", "/api/rx/focus", '{"band":"auto"}')[0] == 403)
        # 2°. aiming an antenna: the list, what a page that listens is told, and the end. The measuring itself is in test_live_path.py
        def told(n):
            """a page that listens until it has been told n things, or for a minute: a list first, then one at a time"""
            L, e = [], time.time() + 60
            with urllib.request.urlopen("http://127.0.0.1:%d/api/aim/live" % port, timeout=30) as r:
                while len(L) < n and time.time() < e:
                    l = r.readline()
                    if l.startswith(b"data:"): L.append(json.loads(l[5:]))
            return L[0] + L[1:]
        order = lambda id: ask(port, "POST", "/api/rx/aim", json.dumps(dict(target=id)), **J); shape = lambda L: ({tuple(q) for q in L if "state" not in q}, {q["id"] for q in L}); T = ask(port, "GET", "/api/aim")[1]
        a, b = [(order(id)[0], shape(told(4))) for id in ("mast:2142.0:150", "gnss")]; on = ask(port, "GET", "/api/aim")[1]; no = order("915")[0]; alone, page.aim.ALONE = page.aim.ALONE, 0; e = time.time() + 30
        while time.time() < e and ask(port, "GET", "/api/aim")[1]["on"]: time.sleep(.2)
        end = told(1)[0]; H.app["orders"].paused = True; paused = order("gnss"); H.app["orders"].paused = False; page.aim.ALONE = alone
        check("aiming: satellites before masts, each with what it is good for, and no address for a phone while only this computer can open the page", [t["id"] for t in T["targets"]] == ["siriusxm:2330", "gnss", "sat:1992.5", "masts:2110-2180", "mast:2142.0:150"] and all(t["good_for"] == page.aim.GOOD_FOR[t["kind"]] for t in T["targets"]) and (T["on"], T["left_s"], T["open"]) == (None, None, None))
        band = lambda switch, ctl: [t["id"] for t in page.aim.targets(settings.DEFAULTS, {k: dict(avg_db=[65.0, 60.0] * 9, ctl_db=ctl and [60.0 - ctl[k]] * 18) for k in ("2496-2690", "1930-1990")}, [], False, switch) if t["kind"] == "masts"]
        check("aiming at a whole band: the one that stands highest above its control. Without an antenna switch none at all", band(True, {"2496-2690": 1, "1930-1990": 4}) == ["masts:1930-1990"] and band(False, None) == [])
        check("aiming: a page that listens gets exactly the fields that it knows, no position among them. Without one it ends by itself, and a station that is paused says so", a == (200, ({("t", "id", "db", "own", "clip")}, {"mast:2142.0:150"})) and b == (200, ({("t", "id", "valid", "mode", "used", "hdop", "pps", "ppm", "sats")}, {"gnss"})) and on["on"] == "gnss" and 0 < on["left_s"] <= page.aim.LONGEST and no == 400 and (end["state"], end["why"]) == ("ended", "No page was listening any more") and paused == (400, {"error": "The station is paused. Press Resume, then it can aim"}))
        # 2'. a foreign web page: may read when it is named in the settings, may never give orders
        def door(port, method, path, origin, body=None, **h):
            """-> status, headers that open something to other pages"""
            c = http.client.HTTPConnection("127.0.0.1", port, timeout=10); c.request(method, path, body, {"Origin": origin, **h}); r = c.getresponse(); r.read(); c.close(); return r.status, {k: v for k, v in r.getheaders() if k.startswith("Access-Control-") or k == "Vary"}
        LTS = "https://listentospace.com"; FOUR = ("/api/state", "/api/sky", "/api/history?band=2400-2484", "/api/stations"); ASK = {"Access-Control-Request-Method": "GET", "Access-Control-Request-Private-Network": "true"}
        check("no web page may read by default", cfg["ALLOW_WEB_ORIGIN"] == "" and all(door(port, "GET", p, LTS) == (200, {}) and door(port, "OPTIONS", p, LTS, **ASK) == (403, {}) for p in FOUR))
        # 2a. photo frames, the kiosk page, and living-room TV streaming
        for p, w in (("/kiosk", b"kiosk.js"), ("/kiosk.js", b"api/kiosk/config"), ("/tv", b"tv.js"), ("/tv.js", b"api/history"), ("/manifest.webmanifest", None), ("/icon.svg", b"<svg"), ("/icon.png", b"\x89PNG")): s, b = ask(port, "GET", p); check("GET %s" % p, s == 200 and (b["display"] == "standalone" and b["background_color"] == "#000000" if w is None else w in b))

        def jpg_info(b):
            """baseline JPEG SOI..EOI -> (width, height, components)"""
            assert b[:4] == b"\xff\xd8\xff\xe0" and b[6:11] == b"JFIF\x00" and b[-2:] == b"\xff\xd9", b[:16]
            i = 2
            while i < len(b) - 2:
                assert b[i] == 0xff; m = b[i + 1]; i += 2
                if m == 0xda: break
                n = struct.unpack_from(">H", b, i)[0]
                if m == 0xc0: prec, h, w, nc = struct.unpack_from(">BHHB", b, i + 2); assert prec == 8; return w, h, nc
                i += n
            raise AssertionError("no SOF0 marker")

        def picture(q, kind="png"):
            """-> width, height, bits per pixel, pixels as rows"""
            s, b = ask(port, "GET", "/api/frame.%s?%s" % (kind, q)); assert s == 200, (q, b)
            if kind == "jpg": w, h, nc = jpg_info(b); return w, h, nc * 8, b
            if kind == "bmp": n, _, _, at, _, w, h, _, bits = struct.unpack_from("<IHHIIiiHH", b, 2); assert b[:2] == b"BM" and n == len(b) == at + (w * bits + 31) // 32 * 4 * h; return w, h, bits, b[at:]
            assert b[:8] == b"\x89PNG\r\n\x1a\n" and b[12:16] == b"IHDR" and b[-8:-4] == b"IEND"; w, h, depth, color = struct.unpack_from(">IIBB", b, 16); n = struct.unpack_from(">I", b, 33)[0]; d = zlib.decompress(b[41:41 + n]); assert len(d) == h * (1 + (w * depth * (3 if color == 2 else 1) + 7) // 8); return w, h, depth * (3 if color == 2 else 1), d
        P = {q: picture(q) for q in ("", "w=480&h=320", "palette=eink", "palette=eink&bits=1", "rotate=90", "view=radar", "view=sky", "view=decodes&preset=1024x600", "preset=1280x720", "preset=1920x1080", "w=481&h=323&palette=eink")}; check("pictures: size and kind as asked, and something is on them", [v[:3] for v in P.values()] == [(800, 480, 24), (480, 320, 24), (800, 480, 2), (800, 480, 1), (800, 480, 24), (800, 480, 24), (800, 480, 24), (1024, 600, 24), (1280, 720, 24), (1920, 1080, 24), (481, 323, 2)] and all(len(set(v[3])) > 2 for v in P.values()))
        check("pictures as JPEG (including 720p, 1080p, odd size and e-ink)", [picture(q, "jpg")[:3] for q in ("", "preset=1280x720", "preset=1920x1080", "w=481&h=323&palette=eink", "rotate=90")] == [(800, 480, 24), (1280, 720, 24), (1920, 1080, 24), (481, 323, 24), (800, 480, 24)])
        cj = http.client.HTTPConnection("127.0.0.1", port, timeout=10); cj.request("GET", "/api/frame.jpg?preset=1280x720"); rj = cj.getresponse(); bj = rj.read(); cj.close()
        check("JPEG header: image/jpeg and Refresh-Seconds", rj.status == 200 and rj.getheader("Content-Type") == "image/jpeg" and rj.getheader("Refresh-Seconds") == str(frame_render.DEFAULTS["refresh_s"]) and jpg_info(bj) == (1280, 720, 3))
        saved_np = sys.modules.get("numpy"); sys.modules["numpy"] = None
        try:
            grad = b"".join(bytes((x * 255 // 65, y * 255 // 49, 180 if (x + y) % 2 else 30)) for y in range(49) for x in range(65))
            j_py = frame_render.jpg(65, 49, grad)
        finally:
            if saved_np is not None: sys.modules["numpy"] = saved_np
            else: sys.modules.pop("numpy", None)
        j_np = frame_render.jpg(65, 49, grad)
        check("JPEG pure-stdlib fallback matches NumPy path on odd dimensions", jpg_info(j_py) == (65, 49, 3) and jpg_info(j_np) == (65, 49, 3) and j_py == j_np)

        def read_mjpeg_part(r):
            """read one multipart/x-mixed-replace JPEG frame"""
            line = r.readline()
            while line in (b"\r\n", b"\n"): line = r.readline()
            assert line == b"--frame\r\n", line
            hdrs = {}
            while True:
                h = r.readline()
                if h in (b"\r\n", b"\n", b""): break
                k, v = h.decode("ascii").split(":", 1); hdrs[k.strip().lower()] = v.strip()
            assert hdrs.get("content-type") == "image/jpeg", hdrs
            n = int(hdrs["content-length"]); body = r.read(n); assert len(body) == n; return body

        cm = http.client.HTTPConnection("127.0.0.1", port, timeout=15); cm.request("GET", "/api/stream.mjpeg?interval=2"); rm = cm.getresponse()
        m_ct = rm.getheader("Content-Type"); f1 = read_mjpeg_part(rm); f2 = read_mjpeg_part(rm); rm.close(); cm.close()
        check("MJPEG stream: default 1280x720 multipart frames fit under VLC Android 122,880 B cap", rm.status == 200 and m_ct == "multipart/x-mixed-replace; boundary=frame" and jpg_info(f1) == (1280, 720, 3) and jpg_info(f2) == (1280, 720, 3) and len(f1) < 118000 and len(f2) < 118000)
        check("MJPEG stream: invalid interval and bad options refused with 400", {ask(port, "GET", "/api/stream.mjpeg?" + q)[0] for q in ("interval=1", "interval=301", "interval=0", "interval=-2", "interval=abc", "interval=", "view=../x", "preset=999x999")} == {400})
        held_streams = []
        try:
            for _ in range(page.MAX_STREAMS):
                cs = http.client.HTTPConnection("127.0.0.1", port, timeout=10); cs.request("GET", "/api/stream.mjpeg?w=240&h=160&interval=10"); rs = cs.getresponse()
                assert rs.status == 200 and jpg_info(read_mjpeg_part(rs)) == (240, 160, 3); held_streams.append((cs, rs))
            c5 = http.client.HTTPConnection("127.0.0.1", port, timeout=10); c5.request("GET", "/api/stream.mjpeg?w=240&h=160"); r5 = c5.getresponse(); r5.read(); r5.close(); c5.close()
            check("MJPEG stream: 5th concurrent stream refused with 503 Retry-After", r5.status == 503 and r5.getheader("Retry-After") == "10")
            c_old, r_old = held_streams.pop(); r_old.close(); c_old.close(); del r_old, c_old
            reopened = False
            for _ in range(30):
                c6 = http.client.HTTPConnection("127.0.0.1", port, timeout=10); c6.request("GET", "/api/stream.mjpeg?w=240&h=160&interval=10"); r6 = c6.getresponse()
                if r6.status == 200:
                    reopened = jpg_info(read_mjpeg_part(r6)) == (240, 160, 3); r6.close(); c6.close(); break
                r6.read(); r6.close(); c6.close(); time.sleep(.1)
            check("MJPEG stream: client disconnect releases stream slot cleanly", reopened)
        finally:
            for cs, rs in held_streams: rs.close(); cs.close()
        check("pictures as BMP", [picture(q, "bmp")[:3] for q in ("", "w=481&h=320", "palette=eink", "palette=eink&bits=1")] == [(800, 480, 24), (481, 320, 24), (800, 480, 8), (800, 480, 1)]); check("pictures: size is held within limits, nonsense is refused", picture("w=999999&h=1")[:2] == (1920, 160) and picture("w=-5&h=99999999")[:2] == (240, 1080) and {ask(port, "GET", "/api/frame.png?" + q)[0] for q in ("w=abc", "w=1e3", "view=../x", "palette=red", "rotate=45", "bits=7", "&".join("a%d=1" % i for i in range(50)))} == {400} and ask(port, "GET", "/api/frame.jpg?palette=red")[0] == 400)
        look = lambda q, **h: ask(port, "POST", "/api/kiosk/config", json.dumps(q), **{**J, **h}); K0 = ask(port, "GET", "/api/kiosk/config")[1]; s, K1 = look(dict(preset="480x320", view="radar", refresh_s=60, title="Hall #2")); check("frames follow the settings of the page", s == 200 and K1 == {**K0, "preset": "480x320", "view": "radar", "refresh_s": 60, "title": "Hall #2"} == ask(port, "GET", "/api/kiosk/config")[1] and picture("")[:2] == (480, 320) and picture("w=800&h=480")[:2] == (800, 480))
        check("settings outside the list are refused and change nothing", {look(q)[0] for q in (dict(view="x"), dict(refresh_s=4), dict(refresh_s=301), dict(refresh_s=True), dict(refresh_s="30"), dict(rotate=45), dict(rotate=False), dict(preset="9999x9999"), dict(show_bands=1), dict(title="<b>"), dict(title="x" * 33), dict(title="a\n"), dict(palette=["dark"]), dict(lat=1), dict(view="sky", zzz=1), {}, [], None)} == {400} and ask(port, "GET", "/api/kiosk/config")[1] == K1)
        check("settings from another web page or host name are refused", look(dict(view="sky"), Origin="http://evil.example")[0] == look(dict(view="sky"), Origin="null")[0] == look(dict(view="sky"), Host="evil.example")[0] == ask(port, "POST", "/api/kiosk/config", '{"view":"sky"}')[0] == 403 and all(ask(port, "GET", p, Host="evil.example")[0] == 421 for p in ("/api/frame.png", "/api/frame.jpg", "/api/stream.mjpeg", "/kiosk", "/tv", "/tv.js")))
        st = H.app["store"].state(); st["health"] = {**st["health"], "state": "no board", "what": "could not open /dev/secret-port", "port": "/dev/secret-port"}; t = json.dumps(frame_render.scene(st, H.app["sky"].now, time.time(), True)); check("a picture gets no place, port, area code, cell number, frame number or Doppler", H.app["sky"].now["up"] and not any(w in t for w in ("51.507", "0.1278", "secret", "tac", "cell_id", "enb", "plmn", "raw", "dop", "delay", "port", "lat", "lon")))
        st["bands"] = {k: {**b, "control": None, "ctl_db": None} for k, b in st["bands"].items()}; b = frame_render.Frames().get("png", frame_render.options("", frame_render.DEFAULTS), lambda: frame_render.scene(st, H.app["sky"].now, time.time(), True)); check("a picture from a board without an antenna switch (ESP32-S3)", b[:4] == b"\x89PNG")
        st_null = copy.deepcopy(st); st_null["sat_detection"] = [{**st["sat_detection"][0], "fc_mhz": None}]; sc_null = frame_render.scene(st_null, H.app["sky"].now, time.time(), True)
        check("picture scene handles explicit null fc_mhz safely", any("1992.5 MHz" in q["more"] for q in sc_null["decodes"]))
        # square/portrait radar frame must never wrap negative rows onto the footer, and 1-bit e-ink must not paint sub-threshold noise bars solid black
        many_up = [dict(name="STARLINK-%d" % i, short=str(i), g="d2c", el=30.0, az=(i * 15) % 360, tier=None, says="Predicted", trk=[]) for i in range(25)]
        sc_many = dict(sc_null, up=many_up); sc_few = dict(sc_null, up=many_up[:1])
        px_foot = lambda sc, q: frame_render.Picture(sc, frame_render.options(q, frame_render.DEFAULTS)).draw()[2][-480 * 3 * 24:]
        check("portrait/square radar does not spill negative rows onto the footer", px_foot(sc_many, "w=480&h=480&view=radar") == px_foot(sc_few, "w=480&h=480&view=radar") and px_foot(sc_many, "w=480&h=600&view=radar") == px_foot(sc_few, "w=480&h=600&view=radar"))
        base_b = dict(key="2400-2484", avg=[40.0] * 32, ctl=[40.0] * 32, t=time.time())
        noise_b = dict(key="2400-2484", avg=[40.5] * 32, ctl=[40.0] * 32, t=time.time())
        sig_b = dict(key="2400-2484", avg=[48.0] * 32, ctl=[40.0] * 32, t=time.time())
        ink_px = lambda band: frame_render.Picture(dict(sc_null, bands=[band], decodes=[], up=[]), frame_render.options("w=480&h=320&view=decodes&palette=eink&bits=1", frame_render.DEFAULTS)).draw()[2].count(b"\x00\x00\x00")
        check("1-bit e-ink: sub-threshold noise (+0.5 dB) stays unshaded while real signal (+8 dB) shades bars", ink_px(noise_b) == ink_px(base_b) and ink_px(sig_b) > ink_px(base_b) + 500)
        f = pathlib.Path(d) / "kiosk.json"; check("demo settings stay in memory", not f.exists()); c = frame_render.Config(f); c.set(dict(view="sky")); check("live settings survive a restart, for this user only; a damaged file is not used", frame_render.Config(f).now["view"] == "sky" and f.stat().st_mode & 0o777 == 0o600 and (f.write_text('{"view":"sky","x":1}'), frame_render.Config(f).now)[1] == frame_render.DEFAULTS)
        stop.set(); H.shutdown(); H.server_close()
        # 2b. on the local network: the options, who may ask, and a foreign package called schema (ESP-IDF has one) that must not get in the way
        v = lambda **e: (lambda c: (c["HTTP_HOST"], c["HTTP_PORT"]))(settings.load(e, root=pathlib.Path(d))); check("address: this computer only by default, OBSERVATORY_HOST and OBSERVATORY_PORT change it", v() == ("127.0.0.1", 8080) and v(OBSERVATORY_HOST="0.0.0.0", OBSERVATORY_PORT="9000") == ("0.0.0.0", 9000))
        (pathlib.Path(d) / ".env").write_text("OBSERVATORY_HOST=0.0.0.0\n"); check("the same from .env", v() == ("0.0.0.0", 8080)); (pathlib.Path(d) / ".env").unlink(); (pathlib.Path(d) / "other").mkdir(); (pathlib.Path(d) / "other/schema.py").write_text("")
        q = subprocess.Popen([sys.executable, str(R / "observatory/server.py"), "--demo", "--host", "0.0.0.0", "--port", "0"], stdout=subprocess.PIPE, text=True, env={**os.environ, "OBSERVATORY_HOST": "127.0.0.1", "PYTHONPATH": d + "/other"}); l = q.stdout.readline(); m = re.search(r"http://0\.0\.0\.0:(\d+)/", l); check("--host 0.0.0.0 wins over the environment and says that the page is open", bool(m) and "open to your network" in q.stdout.readline())
        if m:
            port = int(m[1]); me = socket.gethostname().split(".")[0]; at = lambda h: ask(port, "GET", "/api/state", Host=h)[0]; check("on the network: reached by address and by its own name, not by a foreign one", [at(h) for h in ("192.0.2.7:%d" % port, me, me + ".local:%d" % port, "evil.example", me + ".evil.example")] == [200, 200, 200, 421, 421])
            o = lambda origin: ask(port, "POST", "/api/rx/focus", '{"band":"auto"}', Host="192.0.2.7:%d" % port, Origin=origin, **J)[0]; check("on the network: orders only from this page", [o("http://192.0.2.7:%d" % port), o("http://evil.example"), o("http://192.0.2.8:%d" % port)] == [200, 403, 403])
        q.terminate(); q.wait()
        # 2c. --allow-listentospace, and what stays closed
        q = subprocess.Popen([sys.executable, str(R / "observatory/server.py"), "--demo", "--port", "0", "--allow-listentospace", "--region", "eu"], stdout=subprocess.PIPE, text=True, env={**os.environ, "ALLOW_WEB_ORIGIN": "https://other.example"}); l = [q.stdout.readline() for _ in range(3)]; port = int(re.search(r":(\d+)/", l[0])[1]); check("it says who may read", LTS + " may read" in l[2])
        OPEN = {"Access-Control-Allow-Origin": LTS, "Vary": "Origin", "Access-Control-Allow-Private-Network": "true"}; POST = {**ASK, "Access-Control-Request-Method": "POST"}; EVIL = ("https://evil.example", "http://listentospace.com", LTS + ".evil.com", "https://www.listentospace.com", LTS + ":8443", LTS + "/", "https://LISTENTOSPACE.com", "https://other.example", "null", "*", "")
        check("listentospace.com may read four addresses", all(door(port, "GET", p, LTS) == (200, OPEN) for p in FOUR)); check("and gets a yes to its question", all(door(port, "OPTIONS", p, LTS, **ASK) == (200, {**OPEN, "Access-Control-Allow-Methods": "GET"}) for p in FOUR))
        me_ = "http://127.0.0.1:%d" % port; check("a foreign page gets nothing of aiming, not even the one that may read the rest", all(door(port, "GET", p, o, **h) == (403, {}) for p in ("/api/aim", "/api/aim/live") for o, h in ((LTS, {}), ("https://evil.example", {}), ("null", {}), (me_, {"Sec-Fetch-Site": "cross-site"}))) and door(port, "OPTIONS", "/api/aim/live", LTS, **ASK) == (403, {}) and door(port, "GET", "/api/aim", me_) == (200, {}))
        ORDERS = (("/api/rx/focus", '{"band":"2320-2345"}'), ("/api/rx/pause", '{"paused":true}'), ("/api/rx/aim", '{"target":"gnss"}'), ("/api/kiosk/config", '{"view":"sky"}'), ("/api/state", "{}")); before = ask(port, "GET", "/api/state")[1], ask(port, "GET", "/api/kiosk/config")[1]
        check("it cannot give orders, not even ask to", all(door(port, "POST", p, LTS, b, **{"Content-Type": t}) == (403, {}) and door(port, "OPTIONS", p, LTS, **POST) == (403, {}) for p, b in ORDERS for t in ("application/json", "text/plain"))); after = ask(port, "GET", "/api/state")[1], ask(port, "GET", "/api/kiosk/config")[1]; check("and nothing has changed", [after[0][k] for k in ("focus", "paused")] == [before[0][k] for k in ("focus", "paused")] == ["auto", False] and after[1] == before[1])
        cm_cors = http.client.HTTPConnection("127.0.0.1", port, timeout=10); cm_cors.request("GET", "/api/stream.mjpeg?w=240&h=160", headers={"Origin": LTS}); rm_cors = cm_cors.getresponse(); stream_cors = {k: v for k, v in rm_cors.getheaders() if k.startswith("Access-Control-") or k == "Vary"}; rm_cors.close(); cm_cors.close()
        check("nothing else is open to it", all(door(port, "GET", p, LTS)[1] == door(port, "OPTIONS", p, LTS, **ASK)[1] == {} for p in ("/", "/app.js", "/kiosk", "/tv", "/tv.js", "/api/kiosk/config", "/api/frame.png", "/api/frame.jpg", "/api/export/towers.csv", "/api/export/passes.json", "/api/records", "/api/aim", "/api/state/", "/none")) and door(port, "GET", "/api/records", LTS)[0] == 403 and door(port, "OPTIONS", "/api/stream.mjpeg", LTS, **ASK) == (403, {}) and rm_cors.status == 200 and stream_cors == {} and door(port, "GET", "/api/state", LTS, Host="evil.example") == (421, {}))
        check("%d other origins are refused" % len(EVIL), all(door(port, "GET", "/api/state", e) == (200, {}) and door(port, "OPTIONS", "/api/state", e, **ASK) == (403, {}) for e in EVIL) and all(door(port, "POST", "/api/rx/focus", e, '{"band":"auto"}', **J) == (403, {}) for e in EVIL if e)); check("the page itself still gives orders", ask(port, "POST", "/api/rx/focus", '{"band":"2320-2345"}', Origin="http://127.0.0.1:%d" % port, **J)[0] == 200)
        check("the synthetic recording keeps its own bands", "synthetic" in l[1] and before[0]["region"] == "US" and before[0]["choices"] == ["auto", "1992.5", *bands.REGIONS["US"]]); q.terminate(); q.wait()
        # 2d. guests (guests.py): two antennas in opposite corners of one area, one of them on a mountain, with the same receptions. What guests get is the same to the last byte, so nothing in it can tell where in the area an antenna is
        T = time.time(); at = lambda q: receiver.utc(T - q); CORNERS = ((51.01, -1.99, 0.0), (51.99, -0.01, 1.5)); craft = page.spacecraft.parse("d2c", page.demo_constellation.text(T).replace("DEMOSAT-", "STARLINK-")) + page.spacecraft.parse("sxm", page.demo_constellation.geo_text(T))
        high = [c for c in craft if c.gid == "d2c" and min(page.P.look(c.sat, T - 9, page.P._site(*q))[0] for q in CORNERS) > 10][:4]; feed = [dict(type="health", ts_utc=at(1), state="no board", what="no /dev/ttyACM0", port="/dev/ttyACM0", chip="esp32c6", clock_ppm=2.5, gps=dict(heard=dict(GPS=[5])))]
        feed += [dict(type="sat_detection", ts_utc=at(9 - i), fc_mhz=1992.5, pci=7 + i, mib_sigma=20.0, doppler_hz=731.0, drift_hz_s=44.0, delay_us=12.3, frame_number=77, clock_ppm=2.5, sib1=dict(enb_id=int(c.name[9:]), plmns=["310-830"], tac=4711, raw_hex="00")) for i, c in enumerate(high)]
        feed += [dict(type="cell", tech="LTE", ts_utc=at(8), band="PCS", tier="MIB", fc_mhz=1972.0, pci=321, snr_db=12.0, bw_mhz=10), dict(type="cell_sib1", ts_utc=at(8), fc_mhz=1972.0, pci=321, plmns=["310-410"], tac=4711, enb_id=40321, cell_id_hex="0x09d8107", raw_hex="00")]
        feed += [dict(type="band", band="2320-2345", name="SDARS", ts_utc=at(5), f0_mhz=2320.0, step_mhz=1.0, gain=60, avg_db=[4.0, 9.0], peak_db=[5.0, 9.0], ctl_db=[4.0, 4.0], lines=[], carriers=[dict(service="Sirius 2330.2 MHz", excess_db=5.0)], repeater_bands=[], control=True)]; mine, theirs, clock = [], [], time.time
        for q in CORNERS:
            was, page.Sky.start = page.Sky.start, lambda s: None
            try: H, stop = page.start({**settings.DEFAULTS, "HTTP_PORT": 0, "DATA_DIR": tempfile.mkdtemp(dir=d), "ALLOW_WEB_ORIGIN": LTS, **dict(zip(("LAT", "LON", "ALT_KM"), q))})
            finally: page.Sky.start = was
            sky = H.app["sky"]; sky.craft = craft; page.P.set_site(*q); [H.app["store"].add(sky.judge(copy.deepcopy(r))) for r in feed]; sky.look(T); threading.Thread(target=H.serve_forever, daemon=True).start()

            def get(path, **h): c = http.client.HTTPConnection("127.0.0.1", H.server_address[1], timeout=60); c.request("GET", path, headers=h); r = c.getresponse(); b = r.read(); c.close(); assert r.status == 200, path; return b
            time.time = lambda: T
            try: mine.append([json.loads(get(p)) for p in ("/api/state", "/api/sky")]); theirs.append([get(p, **h) for p in ("/api/state", "/api/sky") for p, h in ((p, dict(Origin=LTS)), (p + "?for=guests", {}))] + [get("/api/frame.png?w=480&h=320&view=" + v) for v in ("split", "sky", "radar")])
            finally: time.time = clock; stop.set(); H.shutdown(); H.server_close()
        a, k = json.loads(theirs[0][0]), json.loads(theirs[0][2]); told = [w for w in ("pci", "clock_ppm", "doppler_hz", "drift_hz_s", "delay_us", "frame_number", "tac", "enb_id", "enb", "cell_id_hex", "raw_hex", "gps", "port", "km", "dop", "note", "/dev/ttyACM0") if any((w if "/" in w else '"%s"' % w).encode() in b for b in theirs[0][:4])]
        check("guests get the same sky, records and pictures from everywhere in an area of four characters, seen from its middle, and nothing measured that tells the place. The owner still gets it all", len(high) == 4 and theirs[0] == theirs[1] and theirs[0][0] == theirs[0][1] and theirs[0][2] == theirs[0][3] and not told and a["site"] == dict(lat=51.5, lon=-1.0, set=True) and [r["match"]["name"] for r in a["sat_detection"]] == [c.name for c in high] and {c.name for c in high} <= {c["name"] for c in k["up"] if c["heard"]}
              and all(S["site"] == dict(lat=q[0], lon=q[1], set=True) and S["sat_detection"][0]["doppler_hz"] == 731.0 and S["cell_sib1"][0]["enb_id"] == 40321 and K["up"][0]["km"] for q, (S, K) in zip(CORNERS, mine)) and [c["az"] for c in mine[0][1]["up"]] != [c["az"] for c in mine[1][1]["up"]]); page.P.set_site(*page.DEMO_SITE)
        # 2e. regions, frequencies, settings validation, and addon follow/rotation
        get = lambda **e: settings.load(e, root=pathlib.Path(d)); says = lambda k, v: refused(lambda: get(**{k: v}))
        check("settings: US and 1992.5 MHz by default", (get()["REGION"], get()["SAT_FREQ_MHZ"]) == ("US", 1992.5) and [get(REGION=r)["REGION"] for r in ("EU", "apac", "")] == ["EU", "APAC", "US"] and get(REGION="us-east-1", OBSERVATORY_REGION="EU")["REGION"] == "EU" and get(SAT_FREQ_MHZ="2112.55")["SAT_FREQ_MHZ"] == 2112.55)
        check("settings: nonsense is refused", all(says("REGION", v) for v in ("Mars", "us-east-1")) and all(says("SAT_FREQ_MHZ", v) for v in ("", "abc", "nan", "inf", "-1992.5", "1575.42", "2950")) and all(says("ALLOW_WEB_ORIGIN", v) for v in ("*", "null", "https://*", "https://*.listentospace.com", "http://listentospace.com", LTS + "/", LTS + ",https://evil.example", "https://a" + "@b.example", LTS + "\r\nX: 1", "listentospace.com", "http://localhost.evil.com")) and get(ALLOW_WEB_ORIGIN="http://localhost:3000")["ALLOW_WEB_ORIGIN"])
        envp = pathlib.Path(d) / ".env"; envp.write_text('STATION_NAME="A # B"\n', encoding="utf-8")
        ex_d = pathlib.Path(d) / "envex"; ex_d.mkdir(); (ex_d / ".env").write_text((R / ".env.example").read_text()); ex_c = settings.load({}, ex_d); check(".env.example loads cleanly with defaults", ex_c["CLOCK_PPM"] == "" and ex_c["NETWORK_VIEW_URL"] == ex_c["SHARE_LISTENTOSPACE_PUBLIC"] == ex_c["SHARE_COARSE_GRID"] == ex_c["SHARE_RECEPTION_HISTORY"] == ex_c["SHARE_GNSS_SATELLITES"] == ex_c["SHARE_SIRIUSXM"] == "")
        check("settings: public sharing is off by default; 1, true and yes switch it on, all else is refused, and so is a place that is no cell", [get(SHARE_LISTENTOSPACE_PUBLIC=v)["SHARE_LISTENTOSPACE_PUBLIC"] for v in ("", "0", "false", "No", "1", "true", "YES")] == [""] * 4 + ["1"] * 3 and get()["SHARE_LISTENTOSPACE_PUBLIC"] == get()["SHARE_COARSE_GRID"] == "" and get(SHARE_COARSE_GRID="FM18")["SHARE_COARSE_GRID"] == "FM18" and all(says("SHARE_LISTENTOSPACE_PUBLIC", v) for v in ("2", "on", "public", LTS)) and all(says("SHARE_COARSE_GRID", v) for v in ("fm18", "FM1", "FM18ab", "ZZ18", "51.5")))
        check("settings: a history, the satellites of a GPS module, and SiriusXM are off by default and never come with sharing or a cell; each is switched on like sharing", all(get(SHARE_LISTENTOSPACE_PUBLIC="1", SHARE_COARSE_GRID="FM18")[k] == "" and [get(**{k: v})[k] for v in ("0", "No", "1", "YES")] == ["", "", "1", "1"] and all(says(k, v) for v in ("2", "on", "FM18")) for k in ("SHARE_RECEPTION_HISTORY", "SHARE_GNSS_SATELLITES", "SHARE_SIRIUSXM")))
        check("quoted # in .env preserved and invalid settings refused", get(DATA_DIR=d)["STATION_NAME"] == "A # B" and all(refused(settings.load, e, pathlib.Path(d)) for e in ({"MAX_DIE_C": "nan"}, {"ANTENNA": "2"}, {"HTTP_PORT": "99999"}, {"ALT_KM": "101"}, {"CLOCK_PPM": "inf"})))
        envp.unlink()
        adir = pathlib.Path(d) / "addons"; adir.mkdir(); fp = adir / "a.jsonl"; fp.write_text('{"ts_utc":"2030-01-01T00:00:00Z","title":"first","freq_mhz":100.0}\n', encoding="utf-8")
        check("addon_pipe ignores bool/non-finite freq_mhz", all(addon_pipe.convert(dict(title="t", freq_mhz=v))["freq_mhz"] is None for v in (True, float("nan"), float("inf"))) and addon_pipe.convert(dict(title="t", freq_mhz=433.92))["freq_mhz"] == 433.92)
        seen_a = []; st_f = threading.Event()
        class _Sink:
            add = staticmethod(seen_a.append)
        tf = threading.Thread(target=page.follow, args=(_Sink(), dict(DATA_DIR=d, ADDONS="a"), st_f), daemon=True); tf.start()
        for _ in range(40):
            if seen_a: break
            time.sleep(.1)
        fp.rename(adir / "a.jsonl.1"); fp.write_text('{"ts_utc":"2030-01-01T00:00:01Z","title":"second","freq_mhz":101.0}\n', encoding="utf-8")
        for _ in range(40):
            if len(seen_a) >= 2: break
            time.sleep(.1)
        st_f.set(); tf.join(3); check("addon follow survives log rotation", [r["title"] for r in seen_a] == ["first", "second"])
        chips = ("esp32c6", "esp32s3", "esp32", "?"); us = ["2400-2484", "1930-1990", "2110-2180", "2200-2290", "2320-2345", "2496-2690", "5745-5825"]; check("US: bands and sweeps as ever, on every chip", bands.heard_by("esp32c6") == us and bands.heard_by("esp32s3") == us[:-1] and all(bands.fit(k, c) == bands.BANDS[k] for k in us for c in chips) and receiver.Orders().BANDS == ("auto", "1992.5", *us) and receiver.SEARCH["US"] == [1936, 1948, 1960, 1972, 1984, 2116, 2128, 2140, 2152, 2164, 2176, 2355, *range(2502, 2684, 12)])
        check("EU and APAC: their bands", bands.heard_by("esp32c6", "EU") == ["2400-2484", "1805-1880", "2110-2170", "2200-2290", "2620-2690"] and bands.heard_by("esp32s3", "APAC") == ["2400-2484", "1805-1880", "2110-2170", "2300-2400", "2496-2690"] and set(sum(bands.REGIONS.values(), ())) == set(bands.BANDS) == set(schema.BANDS))
        F = {(k, c): bands.fit(k, c) for k in bands.BANDS for c in chips if bands.BANDS[k][-1] == 1}; check("no sweep leaves the range of the chip, none has a hole, all are as wide as their name unless the chip ends it", all(a * 1000 <= f[4] and f[4] + f[5] * (f[6] - 1) + 500 <= z * 1000 and a <= f[2] <= z and f[4] / 1000 - 17 < f[9] and f[9] + f[10] * (f[11] - 1) < (f[4] + f[5] * (f[6] - 1)) / 1000 + 17 for (k, c), f in F.items() for a, z in [bands.reach(c)]) and [(f[9], f[9] + f[10] * (f[11] - 1)) for f in (F["1805-1880", c] for c in chips[:2])] == [(1805, 1880), (1830, 1880)])
        check("every part of a cellular band is searched for cells", all(any(abs(lo - f) <= 6.9 for lo in receiver.SEARCH[r]) for r in ("EU", "APAC") for a, z, _ in receiver.CELLULAR[r] for f in range(a + 3, z - 2)))
        # 2e. a headless computer with everything at once: open to the network, shared on ListenToSpace, read by its web page, reporting to a private collector. The whole program in a process of its own.
        # Replaced: the HTTPS request (in the home "away" there is no internet), the orbits, the board, the ten minutes to the collector, and the address that the questions come from, which is another computer here
        LAN = """import pathlib, socket, sys; sys.path.insert(0, sys.argv.pop(1)); import server as S, settings; HOME = pathlib.Path.home()
def submit(*a):
    if HOME.name == "away": raise socket.gaierror(-3, "Temporary failure in name resolution")
    return 204
S.member_sender.submit = submit; S.spacecraft.catalogue = lambda *a: []; load, go = settings.load, S.start; settings.load = lambda e: load(e, HOME); S.start = lambda cfg, demo: go(cfg, demo, .5)
S.receiver.Receiver = type("Board", (), dict(__init__=lambda s, cfg, emit, orders, stop: s.__dict__.update(emit=emit, stop=stop), run=lambda s: (s.emit(dict(type="health", ts_utc=S.receiver.utc(), state="receiving", chip="esp32c6", gps=dict(valid=True, used=1, heard=dict(GPS=[5])))), s.stop.wait())))
take = S.ThreadingHTTPServer.get_request; S.ThreadingHTTPServer.get_request = lambda s: (take(s)[0], ("192.0.2.20", 50000)); sys.exit(S.main())"""
        SHARE, BACK = "--share-listentospace-public", "--withdraw-listentospace-public"; clean = {k: v for k, v in os.environ.items() if k not in settings.DEFAULTS and k not in settings.NAMES}; mode = lambda f: f.stat().st_mode & 0o777; Q = {}
        own_c = collector.serve(port=0, db=d + "/own.sqlite3", token="secret", rate=1000); threading.Thread(target=own_c.serve_forever, daemon=True).start(); own_url = "http://127.0.0.1:%d" % own_c.server_address[1]; dot_env = "OBSERVATORY_HOST=0.0.0.0\nSHARE_LISTENTOSPACE_PUBLIC=1\n"
        for name, lines, *options in (("all", "AGGREGATOR_URL=%s\nAGGREGATOR_TOKEN=secret\nSHARE_LOCATION_PRECISION=none\nSHARE_COARSE_GRID=FM18\n" % own_url, "--host", "0.0.0.0", SHARE, "--allow-listentospace", "--share-coarse-grid", "IO91"), ("dotenv", dot_env + "NETWORK_VIEW_URL=%s\n" % own_url), ("away", dot_env + "LAT=38.5\nLON=-77\nSHARE_COARSE_GRID=FM18\nSHARE_RECEPTION_HISTORY=1\n"), ("preview", dot_env + "SHARE_COARSE_GRID=FM18\nSHARE_GNSS_SATELLITES=1\n", "--preview-listentospace-public", "--share-siriusxm"), ("demo", dot_env + "SHARE_COARSE_GRID=FM18\nSHARE_SIRIUSXM=1\n", "--demo"), ("demo, a cell only", "OBSERVATORY_HOST=0.0.0.0\nSHARE_COARSE_GRID=FM18\n", "--demo")):
            h = pathlib.Path(d) / name; h.mkdir(); (h / ".env").write_text(lines); Q[name] = subprocess.Popen([sys.executable, "-c", LAN, str(R / "observatory"), "--port", "0", *options], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env={**clean, "HOME": str(h)})
        ON = "ListenToSpace.com public sharing: ON (%s, headless background sender, no browser needed; sends every 10 min, next window at 00:00 UTC, %s)"; SAY = {"all": ("private collector: %s, place: none" % own_url, ON % ("enrolled", "cell IO91")), "dotenv": ("private collector: %s, view only" % own_url, ON % ("enrolled", "no place")), "away": ("private collector: off", ON % ("not enrolled yet: Temporary failure in name resolution; tries again by itself", "cell FM18, daily totals kept for a year")),
               "preview": ("private collector: off", "ListenToSpace.com public sharing: PREVIEW (nothing is sent and no key is read; what would become public is shown here every 10 min, next window at 00:00 UTC, cell FM18, satellites that the GPS module hears, carrier energy on SiriusXM satellite frequencies (not decoded))"), **dict.fromkeys(("demo", "demo, a cell only"), ("private collector: off", "demo mode: ListenToSpace public sharing off (synthetic signals)"))}
        for name, q in Q.items():
            l = []
            while not l or l[-1] and not l[-1].startswith(("ListenToSpace.com public sharing", "demo mode")): l.append(q.stdout.readline())
            m = re.search(r"http://0\.0\.0\.0:(\d+)/", l[0]); say = tuple(re.sub(r"at \d\d:\d0 UTC", "at 00:00 UTC", x.rstrip("\n")) for x in l[-2:]); f = pathlib.Path(d) / name / ".config/listentospace/station"
            check("headless, %s: it starts, says that the page is open, and whether it shares" % name, bool(m) and "open to your network" in l[1] and say == SAY[name])
            if "demo" in name: check("a demo makes no key, whatever .env says", not f.exists())
            if "demo" in name or not m: q.terminate(); q.wait(); continue
            if name == "preview": S = ask(int(m[1]), "GET", "/api/state")[1]["member_sharing"]; check("a preview makes no key, whatever .env says, and its own page says that nothing is sent", not f.exists() and S["state"].startswith("preview, nothing is sent; ") and (S["sharing"], S["last_accepted_utc_slot"]) == (False, None)); q.terminate(); q.wait(); continue
            port = int(m[1]); at = "192.0.2.7:%d" % port; see = lambda host=at, **g: ask(port, "GET", "/api/state", Host=host, **g); from_ = lambda v: {"Sec-Fetch-Site": v}; e = time.time() + 15
            while time.time() < e and not see()[1].get("member_sharing", {}).get("sharing"): time.sleep(.2)
            own = [see(), see(socket.gethostname().split(".")[0] + ".local:%d" % port), see(Origin="http://" + at), see(**from_("same-origin")), see(**from_("none"))]
            other = [see(Origin=o) for o in (LTS, "https://evil.example", "http://192.0.2.8:%d" % port, "null", "http://[::1")] + [see(**from_(v)) for v in ("cross-site", "same-site", "?")] + [see(Origin="http://" + at, **from_("cross-site"))]
            check("its own page shows on another computer that it shares", all(s == 200 and S["health"]["chip"] == "esp32c6" and S["health"]["gps"]["heard"] == dict(GPS=[5]) and S.get("member_sharing") == dict(sharing=True, visibility="public", state="receiver offline or waiting for a fresh audit", last_accepted_utc_slot=None) for s, S in own))
            check("a foreign page does not learn that, nor which satellites a GPS module hears, not even the one that may read the rest", all(s == 200 and S["mode"] == "live" and S["health"]["chip"] == "esp32c6" and "gps" not in S["health"] and "member_sharing" not in S for s, S in other) and [door(port, "GET", "/api/state", LTS), door(port, "OPTIONS", "/api/state", LTS, **ASK)] == ([(200, OPEN), (200, {**OPEN, "Access-Control-Allow-Methods": "GET"})] if name == "all" else [(200, {}), (403, {})]))
            G = {p: ask(port, "GET", p, Host=at) for p in ("/", "/app.js", "/kiosk", "/api/sky", "/api/kiosk/config", "/api/frame.png")}; o = lambda origin: ask(port, "POST", "/api/rx/focus", '{"band":"2400-2484"}', Host=at, Origin=origin, **J)[0]
            check("the whole page works there meanwhile, and orders only from it", all(s == 200 and b for s, b in G.values()) and b"app.js" in G["/"][1] and [o(LTS), see()[1]["focus"], o("http://" + at), see()[1]["focus"]] == [403, "auto", 200, "2400-2484"])
            if name == "all":
                e = time.time() + 15
                while time.time() < e and (see()[1]["sharing"]["status"], see()[1]["network"]) != ("reported", "connected"): time.sleep(.2)
                S = see()[1]; check("and the private collector gets its reports, too", S["sharing"] == dict(on=True, precision="none", status="reported") and S["network"] == "connected" and 1 <= len(ask(own_c.server_address[1], "GET", "/api/v1/feed")[1]["reports"]) <= 2 and S["member_sharing"]["sharing"])
            keys = {k.name: k.read_text().strip() for k in f.iterdir()}; api = json.dumps([own, other, G["/api/sky"], G["/api/kiosk/config"]]); t = api + str(G); check("the keys are for this user only, and nothing of them or their place is on the page", mode(f) == 0o700 and {k: mode(f / k) for k in keys} == {"join.key": 0o600, "report.key": 0o600} and not any(w in t for k in keys.values() for w in (k, hashlib.sha256(bytes.fromhex(k)).hexdigest(), str(h.parent))) and not any(w in api for w in (".config", ".key", "Bearer")))
            q.terminate(); check("it ends cleanly", q.wait(30) == 0)
        own_c.shutdown(); own_c.server_close(); own_c.store.db.close()
        # 2f. when sharing cannot start or be taken back it says why, and gives nothing away. submit gets the key, so the errors here carry it where a careless message would show it
        h = pathlib.Path(d) / "home"; f = h / ".config/listentospace/station"; real = h / "real"; f.mkdir(parents=True); f.chmod(0o755); before = os.environ.get("HOME"), member_sender.submit, sys.argv, page.start, settings.load; os.environ["HOME"] = str(h); asked = []

        def throw(e): raise e
        def site(answer): member_sender.submit = lambda body, key, path=member_sender.REPORT: (asked.append(path), answer(key) if callable(answer) else answer)[1]
        def says(answer, *options):
            """what the program prints until it ends, when the request ends like this: an HTTP status, or a function of the key that raises"""
            out = io.StringIO(); site(answer); sys.argv = ["server.py", *options]
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
                try: page.main()
                except SystemExit as e: print(e)
            return out.getvalue()
        def private(create):
            try: return member_sender.auto_directory(create=create) == f
            except ValueError as e: return str(e)
        def enroll(answer): site(answer); return member_sender.open_enrollment(f)
        try:
            page.start = lambda *a: throw(AssertionError("nothing here may start the server")); settings.load = lambda e: before[4]({k: v for k, v in e.items() if k not in settings.DEFAULTS or k.startswith("SHARE_")}, h)
            NO = "station credential directory must be private (mode 0700)"; loose = private(False), mode(f), private(True), mode(f); check("key folder open to others: taking back refuses it as it is, sharing makes it 0700", loose == (NO, 0o755, True, 0o700))
            f.rename(real); f.symlink_to(real); links = [(real.chmod(m), private(True), mode(real), NO in says(204, SHARE))[1:] for m in (0o755, 0o700)]; f.unlink(); real.rename(f); check("a link in its place is refused, and what it points to stays as it was", links == [(NO, 0o755, True), (NO, 0o700, True)] and asked == [])
            tls = ssl.SSLCertVerificationError(1, "?"); tls.reason, tls.verify_message = "CERTIFICATE_VERIFY_FAILED", "certificate is not yet valid"
            WHY = {"TLS: CERTIFICATE_VERIFY_FAILED, certificate is not yet valid": lambda k: throw(tls), "Temporary failure in name resolution": lambda k: throw(socket.gaierror(-3, "Temporary failure in name resolution")), "timed out": lambda k: throw(TimeoutError("timed out")), "station key folder: Permission denied": lambda k: throw(PermissionError(13, "Permission denied", str(f / k))), "no valid HTTP answer: BadStatusLine": lambda k: throw(http.client.BadStatusLine(k)), "returned HTTP 429": 429, "returned HTTP 403": 403}
            T = [(w, enroll(a)[1]) for w, a in WHY.items()]; check("no answer or a no at the start: a reason, and the key for the next try", all(w in t for w, t in T) and enroll(429)[0] == f / "report.key" and enroll(204) == (f / "report.key", None))
            T += [(": " + w if "HTTP " not in w else w, says(a, BACK)) for w, a in WHY.items()]; (f / "report.key").chmod(0o644); T += [("unsafe credential permissions", says(204, o)) for o in (SHARE, BACK)]; (f / "report.key").chmod(0o600); f.chmod(0o755); T.append((NO, says(204, BACK))); f.chmod(0o700)
            check("each reason is named: TLS, network, time, file, HTTP, status, permissions", [w for w, t in T if w not in t] == []); keys = [k.read_text().strip() for k in f.iterdir()]; check("and no key, no part of one, and no path is in it", len(keys) == 2 and not any(w in t for _, t in T for w in (str(h), ".config", *(k[i:i + 8] for k in keys for i in range(57)))))
            asked.clear(); T = [((h / ".env").write_text(e), says(204, BACK))[1] for e in ("", "SHARE_LISTENTOSPACE_PUBLIC=1\nSHARE_COARSE_GRID=FM18\n", "SHARE_COARSE_GRID=FM18\n")]; check("taken back when the site says so. That enrolls and starts nothing, whatever .env says", all("withdrawal acknowledged" in t for t in T) and asked == [member_sender.REPORT] * 3)
            asked.clear(); A = [401, 204, 204]; T = [says(lambda k: A.pop(0), BACK)]; A = [401, 403]; T += [says(lambda k: A.pop(0), BACK)]; check("taking back with a key that has expired: renewed once, then taken back; a site that no longer accepts the station is named", "withdrawal acknowledged" in T[0] and "returned HTTP 403" in T[1] and "history stays" in T[1] and asked == [member_sender.REPORT, "/api/v1/enroll", member_sender.REPORT] + [member_sender.REPORT, "/api/v1/enroll"])
            (h / ".env").write_text("SHARE_COARSE_GRID=FM18\n"); asked.clear(); T = [says(204, "--share-coarse-grid", "IO91")]; (h / ".env").write_text("SHARE_LISTENTOSPACE_PUBLIC=maybe\n"); T += [says(204)]; (h / ".env").unlink(); T += [says(204, SHARE, "--share-coarse-grid", "51.5"), says(204, SHARE, "--demo"), says(204, "--demo", "--share-coarse-grid", "FM18"), says(204, SHARE, BACK)]
            check("refused before anything is asked: explicit --share-coarse-grid without sharing, neither yes nor no, a place that is no cell, a demo, sharing and taking back at once", [w in t for w, t in zip(["needs public sharing", "SHARE_LISTENTOSPACE_PUBLIC is 1", "is a Maidenhead cell"] + ["sharing needs a real board"] * 2 + ["not allowed with"], T)] == [True] * 6 and asked == [])
            HIST = "--share-reception-history"; T = [says(204, SHARE, HIST), says(204, HIST), says(204, HIST, "--demo"), says(204, BACK, HIST), says(204, SHARE, HIST, "--share-coarse-grid", "FM18")]; (h / ".env").write_text("LAT=51.5\nLON=-0.13\n"); T += [says(204, SHARE, HIST, "--share-coarse-grid", "FM18")]; check("a history without a cell, without sharing, in a demo, while taking back, without LAT and LON, or for a cell in which the antenna is not: refused before anything is asked", [w in t for w, t in zip(["it needs a cell", "needs public sharing", "sharing needs a real board", "history options", "it needs LAT and LON", "LAT and LON are in cell IO91, not in FM18"], T)] == [True] * 6 and asked == [])
            FULL = "SHARE_LISTENTOSPACE_PUBLIC=1\nSHARE_COARSE_GRID=FM18\nSHARE_RECEPTION_HISTORY=1\n"; T = [((h / ".env").write_text(e), says(204))[1] for e in (FULL, FULL + "LAT=51.5\nLON=-0.13\n", FULL.replace("FM18", "") + "LAT=38.5\nLON=-77\n")]; check("and in .env as well: a start that shares without this consent would delete the earlier days of the station, so a mistake sends nothing", [w in t and "Nothing was sent" in t for w, t in zip(["it needs LAT and LON", "LAT and LON are in cell IO91, not in FM18", "it needs a cell"], T)] == [True] * 3 and asked == [])
            check("the cell of a place, on every side of the globe and at its edges", all(member_sender.no_history(la, lo, g) == "" for la, lo, g in ((35.7, 139.7, "PM95"), (-33.9, 151.2, "QF56"), (-34.6, -58.4, "GF05"), (38, -78, "FM18"), (38.999, -76.001, "FM18"), (-90, -180, "AA00"), (90, 179.99, "RR99"), *((*member_sender.grid_centre(g), g) for g in ("DN17", "JO22", "RE78")))) and all(member_sender.no_history(*p, "FM18") for p in ((39, -77), (37.999, -77), (38.5, -76), (38.5, -78.001))))
            MORE, LOOK = ("--share-gnss-satellites", "--share-siriusxm"), "--preview-listentospace-public"; (h / ".env").unlink(); T = [says(204, *o) for o in (*((o,) for o in MORE), *(("--demo", o) for o in (*MORE, LOOK)), *((BACK, o) for o in MORE), (SHARE, LOOK), (LOOK, HIST))]
            check("the satellites of a GPS module or SiriusXM without sharing, in a demo or while taking back, a preview in a demo or together with sharing, and one with a history that sharing would refuse: refused before anything is asked", [w in t for w, t in zip(["needs public sharing"] * 2 + ["sharing needs a real board"] * 3 + ["withdrawal does not take"] * 2 + ["not allowed with", "it needs a cell"], T)] == [True] * 9 and asked == [])
            (h / ".env").write_text("SHARE_LISTENTOSPACE_PUBLIC=0\nSHARE_COARSE_GRID=FM18\nSHARE_RECEPTION_HISTORY=1\nSHARE_GNSS_SATELLITES=1\nSHARE_SIRIUSXM=1\n"); asked.clear()
            try: says(204); ok_pause = False
            except AssertionError as e: ok_pause = "nothing here may start the server" in str(e)
            check("pausing sharing in .env while the settings for a cell, a history, GPS and SiriusXM stay set does not refuse startup", ok_pause and asked == [])
            (h / ".env").unlink(); was, page.receiver.DEC = page.receiver.DEC, h; t = says(204, SHARE); page.receiver.DEC = was; check("without decoders it says so before anything else: no enrolment, no page, no download", t == "decoders not built: run  make -C decoders\n" and asked == [])
            # 2g. what the sender says in the terminal: one line for every window, on a clock that is moved by hand
            W0 = 1893456000; at = [0.0]; ANSWER = {1: 204, 2: lambda k: throw(socket.gaierror(-3, "Temporary failure in name resolution")), 3: 429, 5: 401, 6: 401, 7: lambda k: throw(http.client.BadStatusLine(k))}; enrolls = [503, 204]; off = threading.Event(); off.set()
            member_sender.submit = lambda body, key, path=member_sender.REPORT: enrolls.pop(0) if path != member_sender.REPORT else (lambda a: a(key) if callable(a) else a)(ANSWER[json.loads(body)["slot"] - W0 // 600])

            def by_hand(m, end, chip, more=lambda w, u: ()):
                """what the sender m says until window end is over, 20 s at a time. The board looks for satellites, but not in window 4"""
                class Hand:
                    is_set = staticmethod(lambda: False)
                    def wait(s, _):
                        at[0] += 20; w = int(at[0]) // 600 - W0 // 600; u = receiver.utc(at[0] - 1); [m.observe(r) for r in (dict(type="health", ts_utc=u, state="receiving", chip=chip(w)), *([dict(type="sat_dwell", ts_utc=u)] if w != 4 else []), *more(w, u), dict(type="health", ts_utc=u, state="idle", tx_audit=dict(rx_only=True, after_boot_blocked=0)))]; return w > end
                at[0] = W0 + 30.0; m.stop = Hand(); out = io.StringIO(); now_ = time.time; time.time = lambda: at[0]
                try:
                    with contextlib.redirect_stdout(out): m.run()
                finally: time.time = now_
                return out.getvalue()
            t = by_hand(member_sender.Sender(f / "report.key", None, off), 9, lambda w: "esp32c6" if w < 3 else "esp32s3" if w < 8 else "esp32")
            L = t.splitlines(); check("one line for every window, sent or not, and why. An ESP32-C6 and an ESP32-S3 share, another chip does not", [l[9:] for l in L] == ["ListenToSpace public window 00:%s0Z: %s" % q for q in ((1, "accepted (204)"), (2, "not sent: Temporary failure in name resolution"), (3, "rate limited (429)"), (4, "not sent: no audited scans in the closed window"), (5, "credential expired or not enrolled (401)"))] + ["ListenToSpace public window 01:%s0Z: %s" % q for q in ((0, "credential renewed; waiting for next window (401)"), (1, "not sent: no valid HTTP answer: BadStatusLine"), (2, "not sent: only an ESP32-C6 or ESP32-S3 can share"))] and L[0].startswith("00:20:"))
            check("and no key in it", not any(k.read_text().strip()[i:i + 8] in t for k in f.iterdir() for i in range(57)))
            # 2g'. the same clock with a GPS module and the SiriusXM band. Each window hears something else, and when a window is reported, the next one has already begun
            G = pathlib.Path(d) / "gnss.jsonl"; S0 = W0 // 600; sent = []; member_sender.submit = lambda body, key: (sent.append(body.decode()), 204)[1]; whom = []; member_sender.coincidences = lambda: whom.append(int(at[0]) // 600 - S0) or {}; c6, s3 = (lambda w: "esp32c6"), (lambda w: "esp32s3")
            G.write_text("".join(json.dumps(dict(h=W0 + 600 * w + k + .56, valid=1, mode=3, used=8, prn=prn, lat=51.51, cn0=[41])) + "\n" for w, prn in enumerate((dict(GP=[1]), dict(GP=[9, 3], BD=[11]), dict(GP=[14], GB=[34], GA=[36], GL=[2], GQ=[3]), dict(GP=[30]))) for k in range(600)))
            LEVEL = {1: lambda k: (4.1, .5 + k % 2 / 10, .6), 2: lambda k: (.5, 9.0, -1.0)}      # dB at 2330, 2335 and 2342 MHz in window 1 and 2: the median counts, from 0.6 on

            def air(w, u, control="antenna switch released"):
                yield dict(type="sat_detection", ts_utc=u, pci=377, mib_sigma=30.0, pbch=40, doppler_hz=4321.5, sib1=dict(dci_1a_confirmed=True, enb_id=87654), match=dict(tier=attribution.MOVING, norad=60000 + w, el=33.3))
                yield dict(type="band", band="2320-2345", ts_utc=u, control=control, external_excess_db=9.0 if control else None, carriers=[dict(from_mhz=a, to_mhz=z, excess_db=x, service=n) for (a, z, n), x in zip(bands.SDARS, LEVEL.get(w, lambda k: (9.0, 9.0, 9.0))(int(at[0]) // 20))])
            ALL = dict(history=True, gnss=G, siriusxm=True); base = lambda w: dict(v=6, visibility="public", rx_only=True, slot=S0 + w, dwells=30, detections=30, catalog_ids=[60000 + w]); cell = dict(grid="FM18", sib1_per_10_dwells=None, bands_db=[None] * 3, high_db=[None] * 6, ant_db=None, clock_ok=False, history=True)
            by_hand(member_sender.Sender(f / "report.key", None, off), 3, c6, air); early, plain, sent = whom[:], sent, []; t = by_hand(member_sender.Sender(f / "report.key", "FM18", off, **ALL), 24, c6, air)
            check("a report has exactly the fields that its owner switched on: without the switches neither GPS nor SiriusXM, though both are there", [json.loads(b) for b in plain] == [base(1), base(2)])
            check("a station that shares asks once per window which of its satellites others have reported, after its own report was accepted", early == [2, 3])
            check("and with all of them what was heard in the closed window, nothing of the one that already runs", [json.loads(b) for b in sent[:2]] == [{**base(1), **cell, "gnss": dict(fix=3, used=8, gps=[3, 9], beidou=[11]), "siriusxm": [2330, 2342]}, {**base(2), **cell, "gnss": dict(fix=3, used=8, gps=[14], beidou=[34], galileo=[36], glonass=[2], qzss=[3]), "siriusxm": [2335]}] and [l[9:] for l in t.splitlines()[:2]] == ["ListenToSpace public window 00:%d0Z: accepted (204)" % w for w in (1, 2)])
            # its preview, for four hours: then the report also has numbers that depend on whether the ones before were accepted
            FROM = {'"gnss"': "gnss: from the GPS module, not from the radio of the ESP32\n", '"siriusxm"': "siriusxm: carrier energy on SiriusXM satellite frequencies (not decoded)\n"}; left = iter(sent); asks, key_of = len(calls), member_sender.credential
            want = "".join(l[9:].replace("not sent", "no preview") + "\n" if "not sent" in l else l[9:].replace("accepted (204)", "preview, nothing was sent") + ". This would become public:\n" + (b := next(left)) + "\n" + "".join(n for k, n in FROM.items() if k in b) for l in t.splitlines()); member_sender.submit = member_sender.credential = member_sender.coincidences = lambda *a: throw(AssertionError("a preview asks nobody and reads no key"))
            try: t = by_hand(member_sender.Sender(None, "FM18", off, preview=True, **ALL), 24, c6, air)
            finally: member_sender.credential, member_sender.coincidences = key_of, lambda: {}
            check("the preview shows exactly the bytes of every report and says where they come from, or why there is none. It asks the network for nothing and reads no key: " + sent[0], re.sub(r"(?m)^\d\d:\d\d:\d\d ", "", t) == want and len(sent) == 22 and json.loads(sent[-1])["sib1_per_10_dwells"] == 10 and len(calls) == asks)
            G.unlink(); sent = []; member_sender.submit = lambda body, key: (sent.append(body.decode()), 204)[1]; t = by_hand(member_sender.Sender(f / "report.key", None, off, gnss=G, siriusxm=True), 4, s3, lambda w, u: (*air(w, u, None), *([] if w == 1 else [dict(type="sdars", ts_utc=u, carriers=[dict(mhz=2330.207, found=w == 2 and at[0] % 600 < 60), dict(mhz=2335.305, found=False)])])))
            WHY = "; no siriusxm: "; check("an ESP32-S3 has no antenna switch, so it shows the SiriusXM carriers that it has proven by their modulation, never a level and never that there is none. Without a file there is no GPS. The line of the window says why", [json.loads(b) for b in sent] == [base(1), {**base(2), "siriusxm": [2330]}, base(3)] and [l[9:].split(": ", 1)[1] for l in t.splitlines()] == ["accepted (204); no gnss: there is no gnss.jsonl in DATA_DIR, so no program writes down what the GPS module hears" + q for q in (WHY + "this board has no antenna switch, and in this window it did not look for the modulation of the carriers. That needs NumPy", "", WHY + "no carrier was proven in this window. That was a short look, so it does not mean that there is none")])
        finally: os.environ.pop("HOME"); before[0] is None or os.environ.update(HOME=before[0]); member_sender.submit, sys.argv, page.start, settings.load = before[1:]
        # 2g''. gnss.jsonl: what of it gets into a report, and what gnss_pipe.py writes there
        def gps(*L):
            """lines of gnss.jsonl, (seconds of the window, GPS, BeiDou, other fields) -> what the report of that window gets, and why it gets nothing"""
            G.write_text("".join(json.dumps({"h": W0 + s, "valid": 1, "mode": 3, "used": 8, "prn": {"GP": gp, "BD": bd}, **more}) + "\n" for s, gp, bd, more in sorted(((s, gp, bd, more) for S, gp, bd, more in L for s in S), key=lambda q: q[0]))); return member_sender.gnss_window(G, S0)
        NO = dict(valid=0, mode=1, used=0); block = lambda fix, used, gp, bd, **more: (dict(fix=fix, used=used, gps=gp, beidou=bd, **more), ""); lock = lambda *L: (lambda q: (q["fix"], q["used"]))(gps((range(600), [], [], NO), *((S, [], [], more) for S, more in L))[0])
        few = gps((range(299), [3], [], {}), ([s + .5 for s in range(299)], [3], [], {}))[1]; enough = gps((range(300), [3], [], NO)); old = gps((range(-600, -5), [3], [], {}))[1]; G.write_text("[]\n{}\n"); empty = member_sender.gnss_window(G, S0)[1]; G.unlink(); G.mkdir(); shut = member_sender.gnss_window(G, S0)[1]; G.rmdir()
        check("GPS: 300 different seconds of the window need a line. With fewer there is no block, and the reason is told", enough == block(0, 0, [3], []) and [few, old, empty, shut] == ["gnss.jsonl has lines for only 299 of the 600 seconds, 300 are needed", "the last line of gnss.jsonl is from 2029-12-31 23:59 UTC", "gnss.jsonl has no line of a GPS module", "gnss.jsonl cannot be read: Is a directory"])
        a = gps((range(-600, 0), [1], [1], {}), (range(600), [3], [23], NO), (range(60), [7], [11], NO), ([s / 2 for s in range(118)], [9], [12], NO), (range(30), [], [5], NO), (range(30, 60), [], [], {**NO, "prn": {"GB": [5]}}), (range(60), [], [], {**NO, "prn": {"GA": [2], "GL": [17]}}), (range(59), [], [], {**NO, "prn": {"GL": [3], "GQ": [2]}}), (range(600, 900), [14], [34], {})); L = G.read_bytes().splitlines(True); junk = b'{"h":\n\xff\n[]\n{"h":NaN,"prn":{}}\n{"h":true,"prn":{}}\n{"h":"1","prn":{}}\n' + b"[" * 9000 + b"\n"
        G.write_bytes(b"x" * (5 << 20) + b"\n" + b"".join(L[:900]) + junk + b"".join(L[900:]) + junk + L[0][:40]); check("GPS: a satellite needs a signal in 60 different seconds of the closed window, 118 lines in 59 are not enough, and BD and GB are both BeiDou. A system without such a satellite is not named, only GPS and BeiDou always are. A long file with damaged lines gives the same", a == block(0, 0, [3, 7], [5, 11, 23], galileo=[2], glonass=[17]) == member_sender.gnss_window(G, S0))
        check("GPS: a position needs 60 seconds, too. One in 3D counts for 2D, the satellites in use are a median, and 0 without a position", [lock((range(59), {})), lock((range(60), {})), lock((range(59), {}), ([59], dict(mode=2, used=4))), lock((range(300), dict(used=7)), (range(300, 600), dict(used=10)))] == [(0, 0), (3, 8), (2, 8), (3, 7)])
        ODD = [True, 3.0, "5", None, [7], {"8": 8}, 0, -1, 64, 10 ** 30]; check("GPS: nothing but whole numbers within their limits gets out of the file, no SBAS as GPS, and none as a module counts them", gps((range(600), [], [], {"prn": dict(GP=[*ODD, 33, 32], BD=[*ODD, 201, 63], GA=[*ODD, 37, 301, 36], GL=[*ODD, 33, 65, 32], GQ=[*ODD, 11, 193, 10])})) == block(3, 8, [32], [63], galileo=[36], glonass=[32], qzss=[10]) and {lock((range(600), {k: v})) for k, v in (("valid", True), ("valid", 2), ("mode", 3.0), ("mode", 4), ("used", 8.0), ("used", True), ("used", 65), ("used", None))} == {(0, 0)})
        nmea = lambda *S: b"".join(("$%s*%02X\r\n" % (s, functools.reduce(operator.xor, s.encode()))).encode() for s in S)
        LOCKED = nmea("GNRMC,101530.00,A,5130.6012,N,00007.8034,W,0.013,,010130,,,A", "GNGGA,101530.00,5130.6012,N,00007.8034,W,1,08,1.10,35.7,M,46.9,M,,", "GNGSA,A,3,03,09,30,,,,,,,,,,2.50,1.30,2.10,1", "GNGSA,A,3,11,23,,,,,,,,,,,2.50,1.30,2.10,4", "GPGSV,2,1,06,03,41,111,27,07,15,270,,09,66,010,31,14,06,292,00,1", "GPGSV,2,2,07,30,22,085,08,46,30,200,33,201,10,100,20,1",
                      "BDGSV,1,1,02,11,41,112,27,23,15,271,31", "GBGSV,1,1,04,34,66,013,19,209,07,033,22,437,12,100,30,164,12,100,30,1", "PQGSV,1,1,02,12,46,282,30,19,50,092,,0,4", "PQGSV,1,1,01,04,05,047,27,0,5", "GQGSV,1,1,02,02,70,095,46,11,42,163,35,1", "QZGSV,1,1,02,195,70,095,46,07,42,163,,1", "GPGSV,1,1,04,72,10,100,20,312,10,100,20,421,10,100,20,131,10,100,20",
                      "GAGSV,1,1,04,05,28,167,40,102,69,097,33,336,10,010,22,37,10,010,20,7", "GLGSV,1,1,04,70,41,114,27,,30,200,31,96,05,010,12,33,41,114,27,1", "GIGSV,1,1,01,05,41,114,27,1", "GPGSV,1,1,03,5130.6012,N,00007.8034,7,00007.8034,W,5130,30,0007,8034,35,7") + nmea("GPGSV,1,1,01,22,40,100,40").replace(b",22,", b",21,") + b"\xff$GPGSV,1,1,01,5130.6012\r\n"
        HEARD = '{"GP":[3,9,30],"BD":[9,11,12,21,23,34,37],"GA":[2,5,12,36],"GL":[6,8,32],"GQ":[2,3,4,9]}'; P = pathlib.Path(d) / "gps"; P.mkdir(); P /= "gnss.jsonl"; tick = iter((W0 + .561, W0 + 1.563)); A = page.aim.Aim(receiver.Orders(), lambda gnss: page.aim.targets(get(), {}, [], gnss), lambda: None); A.usb = time.monotonic(); A.start("gnss"); gnss_pipe.keep(gnss_pipe.records([*(LOCKED + nmea("GNGGA,101531.00,,,,,0,00,25.50,,,,,,", "GNGSA,A,1,,,,,,,,,,,,,25.50,25.50,25.50,1", "GPGSV,1,1,00")).splitlines(True), b""], lambda: next(tick), A.module), P)
        check("gnss_pipe.py: the satellites of five systems with a signal, by the numbers that people know, however a module, an LTE modem or gpsd counts and names them, and whether there is a position. Nothing of the place, the time, the directions or the strengths, no sentence with a wrong checksum, no SBAS and no sixth system", P.read_text() == '{"h":%d.56,"valid":1,"mode":3,"used":8,"prn":%s}\n{"h":%d.56,"valid":0,"mode":1,"used":0,"prn":{}}\n' % (W0, HEARD, W0 + 1))
        V = [{k: v for k, v in q.items() if k != "t"} for q in A.values]; A.end(); check("aiming a GPS module on USB: how strong each satellite is reaches the page, the strongest first, and nothing else of what the module says. The file above has none of it", [(q["valid"], q["mode"], q["used"], q["hdop"], q["pps"], q["ppm"]) for q in V] == [(1, 3, 8, 1.1, None, None), (0, 1, 0, None, None, None)] and {(k, n) for k, n, _ in V[0]["sats"]} == {(k, n) for k, v in json.loads(HEARD).items() for n in v} and V[0]["sats"][:3] == [["GQ", 2, 46], ["GQ", 3, 46], ["GA", 5, 40]] and [q[2] for q in V[0]["sats"]] == sorted((q[2] for q in V[0]["sats"]), reverse=True) and V[1]["sats"] == [])
        P.unlink(); q = subprocess.run([sys.executable, str(R / "observatory/gnss_pipe.py"), "-"], input=LOCKED, capture_output=True, env={**clean, "DATA_DIR": str(P.parent)}); l = P.read_text(); one = json.loads(l); private = [P.stat().st_mode & 0o777]; size = [(gnss_pipe.add(P, {**one, "h": k}, 3000, 1500), P.stat().st_size)[1] for k in range(100)]; L = [json.loads(x)["h"] for x in P.read_text().splitlines()]; private.append(P.stat().st_mode & 0o777)
        check("gnss_pipe.py as a program: the same from standard input, for this user only, nothing of it in the terminal, and a full file goes on with its last part", q.returncode == 0 and re.sub(r"\d{10}\.\d+", "0", l) == '{"h":0,"valid":1,"mode":3,"used":8,"prn":%s}\n' % HEARD and not re.search(rb"\$|5130|7\.80|35\.7", q.stdout + q.stderr) and L == list(range(L[0], 100)) and min(size[40:]) > 1400 and max(size) < 3200 and private == [0o600] * 2 and [x.name for x in P.parent.iterdir()] == [P.name])
        # 2h. CelesTrak says no: one question, one line, then silence for as long as it asks for, also after a restart and on a computer without a file from before
        SC = page.spacecraft; at = [time.time()]; T1 = at[0]; asked, said, answer = [], [], [(403, {})]; tle = pathlib.Path(d) / "tle"; note = tle / ".celestrak_backoff"; keep = SC.time, SC.urllib

        def urlopen(q, timeout):
            asked.append(q); a = answer[0]
            if isinstance(a, tuple): raise urllib.error.HTTPError(q.full_url, a[0], "no", a[1], None)
            return io.BytesIO(a.encode())

        def table(text):
            """these elements as CelesTrak answers"""
            exp = lambda t: "%s.%sE%s" % ("-" * (t[0] == "-"), t[1:6], t[6:]); L = text.splitlines(); when = lambda a: (page.datetime.datetime(2000 + int(a[18:20]), 1, 1) + page.datetime.timedelta(days=float(a[20:32]) - 1)).isoformat()
            return HEAD + "".join(",".join((n.strip(), "20%s-%s" % (a[9:11], a[11:17].strip()), when(a), b[52:63].strip(), "." + b[26:33], *(b[k:k + 8].strip() for k in (8, 17, 34, 43)), "0", "U", a[2:7], a[64:68].strip(), b[63:68].strip(), exp(a[53:61]), a[33:43].strip(), exp(a[44:52]))) + "\n" for n, a, b in zip(L[::3], L[1::3], L[2::3]))
        HEAD = "OBJECT_NAME,OBJECT_ID,EPOCH,MEAN_MOTION,ECCENTRICITY,INCLINATION,RA_OF_ASC_NODE,ARG_OF_PERICENTER,MEAN_ANOMALY,EPHEMERIS_TYPE,CLASSIFICATION_TYPE,NORAD_CAT_ID,ELEMENT_SET_NO,REV_AT_EPOCH,BSTAR,MEAN_MOTION_DOT,MEAN_MOTION_DDOT\n"; sky = page.demo_constellation.text(T1); lines = lambda t: [l.strip() for l in t.splitlines()]
        SC.time = types.SimpleNamespace(time=lambda: at[0], sleep=lambda s: None); SC.urllib = types.SimpleNamespace(request=types.SimpleNamespace(Request=urllib.request.Request, urlopen=urlopen)); look_up = lambda: SC.catalogue(str(tle), lambda *a: said.append(" ".join(map(str, a))), ("d2c", "sxm", "gps"))
        try:
            none = look_up(); LINE = "CelesTrak rate-limited (HTTP 403); pausing orbital-element refresh for 2 hours. Reception and ListenToSpace sharing continue normally."; check("HTTP 403 on a new computer: one question under its full name, one line, and a note until when", none == [] and len(asked) == 1 and asked[0].get_header("User-agent") == page.spacecraft.AGENT and said == [LINE + " Until then satellites are counted, not named."] and abs(float(note.read_text()) - T1 - 7200) < 1 and [x.name for x in tle.iterdir()] == [note.name])
            for k in range(23): at[0] = T1 + 300 * (k + 1); look_up()
            check("no question and no line for two hours", len(asked) == len(said) == 1); at[0] = T1 + 7201; answer[0] = table(sky + "SXM-8\n" + "\n".join(sky.splitlines()[1:3]) + "\n"); up = look_up(); check("then it asks again and has the satellites, in the file to the last character as CelesTrak writes them in the old format", len(asked) == 7 and len(said) == 1 and len([c for c in up if c.gid == "d2c"]) == 672 and lines((tle / "d2c.tle").read_text()) == lines(sky))
            at[0] += 5 * 3600; answer[0] = (429, {"Retry-After": "99999"}); old = look_up(); check("HTTP 429 later: the copy from before is used, and the wait it asks for is kept, 6 hours at most", len(asked) == 8 and len(old) == len(up) and said[1:] == [LINE.replace("403", "429").replace("2 hours", "6 hours")] and abs(float(note.read_text()) - at[0] - 21600) < 1)
            at[0] += 21601; answer[0] = (503, {}); look_up(); look_up(); check("overloaded: 15 minutes", len(asked) == 9 and "overloaded (HTTP 503)" in said[2] and "15 minutes" in said[2])
            at[0] += 901; answer[0] = (429, {"Retry-After": "60"}); look_up(); check("the Direct to Cell group is asked for again as soon as the 15 minutes are over", len(asked) == 10 and "GROUP=starlink" in asked[-1].full_url)
            at[0] += 61; answer[0] = (404, {}); SC.catalogue(str(tle), lambda *a: said.append(" ".join(map(str, a))), ("d2c",)); check("and as soon as a Retry-After of 60 s is over", len(asked) == 11 and "GROUP=starlink" in asked[-1].full_url)
            at[0] += 61; SC.catalogue(str(tle), lambda *a: said.append(" ".join(map(str, a))), ("d2c",)); check("any other error: the copy is used, and the next question comes two hours later", len(asked) == 11)
            at[0] += 7201; note.write_text("9e12"); look_up(); check("a note from a clock that was wrong does not stop it for ever", len(asked) == 12 and "GROUP=starlink" in asked[-1].full_url)
            NEW = "QZS-7 (MICHIBIKI-7),2026-182A,2026-12-30T20:10:59.693952,1.00270000,.00063313,4.4961,114.2385,63.1099,296.8000,0,U,100270,999,136,.12345E-4,-.93E-6,0\n"; a, b = SC.elements(HEAD + NEW + "STARLINK-1,broken\n" + NEW.replace("100270", "339999").replace("QZS-7", "LAST"), re.compile("^(QZS|STAR)")).splitlines()[1:]; c = SC.Craft("gps", "QZS-7", a, b)
            check("a satellite with a six-digit number is there, with a letter in the lines and the number everywhere else: " + a, (a[:17], len(a), len(b), c.norad, c.cospar) == ("1 A0270U 26182A  ", 69, 69, 100270, "2026-182A") and page.P.number("1 Z9999U") == 339999 and page.P.number("1  5544U") == 5544 and SC.elements("No GP data found", re.compile(".")) == "")
        finally: SC.time, SC.urllib = keep
        # 2i. answers that are no HTTP, end too early, or hold something else: a thread that asks says so and asks again, and orbits from before stay as they are
        CUT = {"no HTTP": b"nonsense\r\n\r\n", "cut in a chunk": b"HTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\n\r\n1000\r\nabc", "a list": b"HTTP/1.1 200 OK\r\nContent-Length: 2\r\n\r\n[]", "null for the list": b'HTTP/1.1 200 OK\r\nContent-Length: 17\r\n\r\n{"stations":null}'}; sent = [b""]; came = []; srv = socket.create_server(("127.0.0.1", 0)); url = "http://127.0.0.1:%d" % srv.getsockname()[1]

        def broken():
            while True:
                try: c, _ = srv.accept()
                except OSError: return
                with c, c.makefile("rb") as q: came.append(q.readline()); q.read(int(http.client.parse_headers(q).get("Content-Length", 0))); c.sendall(sent[0])      # the whole request first: who hangs up on unread bytes resets the connection
        threading.Thread(target=broken, daemon=True).start(); off = threading.Event(); off.wait = lambda t: threading.Event().wait(.05) or off.is_set()
        for name, a in CUT.items():
            sent[0] = a; off.clear(); came.clear(); n = page.Network(url, off); n.start(); e = time.time() + 10
            while time.time() < e and len(came) < 3: time.sleep(.02)
            alive = n.is_alive(); off.set(); n.join(20); check("the list of a collector, %s: said, and asked again" % name, alive and len(came) >= 3 and n.status.startswith("no answer: "))
        rp = object.__new__(federation.Reporter); rp.__dict__.update(cfg=settings.load({"SHARE_LOCATION_PRECISION": "none"}, root=pathlib.Path(d) / "other"), url=url, demo=True, lock=threading.Lock(), rows=[], key="0" * 32, status="")
        for name in ("no HTTP", "cut in a chunk"): sent[0] = CUT[name]; rp.send(1893456000); check("a report, %s: said, nothing raised" % name, rp.status in ("not reported: BadStatusLine", "not reported: IncompleteRead"))
        SC = page.spacecraft; new = pathlib.Path(d) / "tle2"; new.mkdir(); f = new / "d2c.tle"; good = page.demo_constellation.text(time.time()); whole = table(good).encode(); keep = SC.URL; SC.URL = url + "/%s"
        try:
            for name, a in (("no HTTP", CUT["no HTTP"]), ("cut in a chunk", CUT["cut in a chunk"]), ("shorter than announced", b"HTTP/1.1 200 OK\r\nContent-Length: %d\r\n\r\n" % len(whole) + whole[:len(whole) // 2])):
                f.write_text(good); os.utime(f, (1, 1)); sent[0] = a; said = []; L = SC.fetch("d2c", str(new), lambda *x: said.append(x)); check("orbits, %s: said, and the good copy stays" % name, f.read_text() == good and len(L) == good.count("\n1 ") > 100 and len(said) == 1)
            os.utime(f, (1, 1)); f.write_text("old"); os.utime(f, (1, 1)); sent[0] = b"HTTP/1.1 200 OK\r\nContent-Length: %d\r\n\r\n" % len(whole) + whole; check("control: a whole answer replaces it", len(SC.fetch("d2c", str(new), lambda *x: None)) > 100 and lines(f.read_text()) == lines(good))
        finally: SC.URL = keep; srv.close()
        # 2j. DATA_DIR/tle/local.csv: never fetched; without it nothing changes, with it its satellites appear only in the owner's sky, never for guests
        tle3 = pathlib.Path(d) / "tle3"; tle3.mkdir(); now_l = time.time(); good3 = page.demo_constellation.text(now_l); (tle3 / "d2c.tle").write_text(good3); asked_l, said_l = [], []; keep_u = SC.urllib
        SC.urllib = types.SimpleNamespace(request=types.SimpleNamespace(Request=urllib.request.Request, urlopen=lambda q, timeout: (asked_l.append(q), (_ for _ in ()).throw(AssertionError("local.csv must never hit the network")))[1]))
        try:
            page.P.set_site(51.51, -0.13, 0.0); sky_l = page.Sky(dict(cfg, LAT=51.51, LON=-0.13), page.Store(), False, threading.Event())
            c0 = SC.catalogue(str(tle3), lambda *a: None, ("d2c",)); c1 = SC.catalogue(str(tle3), lambda *a: None, ("d2c", "local"))
            sky_l.craft = c1; sky_l.look(now_l); g0_now, g0_gst = sky_l.now["groups"], sky_l.guests["groups"]
            ref_name = sky_l.now["up"][0]["name"]; ref = next(c for c in c0 if c.name == ref_name); ref_cols = next(r for r in table(good3).splitlines()[1:] if int(r.split(",")[11]) == ref.norad).split(",")
            def local_row(name, catnr, age_d=0):
                q = list(ref_cols); q[0], q[11] = name, str(catnr)
                if age_d: q[2] = page.datetime.datetime.fromtimestamp(now_l - age_d * 86400, page.datetime.timezone.utc).replace(tzinfo=None).isoformat()
                return ",".join(q) + "\n"
            rows_l = [local_row("CBERS 4A", 44883), local_row("SATELIOT_8", 100952), local_row("NOAA 29", 99101), local_row("DUP NUMBER", ref.norad), local_row(ref.name, 99102), local_row("STALE SAT", 99103, 31)] + [local_row("EXTRA-%d" % i, 99200 + i) for i in range(104)]
            (tle3 / "local.csv").write_text(HEAD + "".join(rows_l), encoding="utf-8")
            c2 = SC.catalogue(str(tle3), lambda *a: said_l.append(" ".join(map(str, a))), ("d2c", "local"))
            sky_l.craft = c2; sky_l.skip = {}; sky_l.look(now_l); loc = [c for c in c2 if c.gid == "local"]; up_loc = [u for u in sky_l.now["up"] if u["g"] == "local"]
            guest_blob = json.dumps(sky_l.guests) + json.dumps(frame_render.scene(page.Store().state(), sky_l.guests, now_l))
            check("local.csv: without the file nothing changes; with it at most 100 rows are read, duplicates and orbits older than 30 days are left out, its satellites appear in the owner's sky without Doppler and never for guests, and nobody is asked",
                  asked_l == [] and SC.fetch("local", str(tle3), lambda *a: None) == [] and not (tle3 / "local.tle").exists()
                  and [c.norad for c in c1] == [c.norad for c in c0] and all(g["id"] != "local" for g in g0_now + g0_gst)
                  and len(loc) == 97 and {"CBERS 4A", "SATELIOT_8", "NOAA 29", "EXTRA-93"} <= {c.name for c in loc} and 100952 in {c.norad for c in loc}
                  and not ({"DUP NUMBER", "STALE SAT", "EXTRA-94"} & {c.name for c in loc}) and all(c.mhz is None for c in loc)
                  and said_l == ["local.csv: 1 orbit older than 30 days, left out"]
                  and {"CBERS 4A", "SATELIOT_8", "NOAA 29"} <= {u["name"] for u in up_loc} and all(u["dop"] is None for u in up_loc)
                  and {"id": "local", "name": "From your own file"} in sky_l.now["groups"] and sky_l.now["craft"]["CBERS 4A"][0] == "local" and sky_l.now["craft"]["CBERS 4A"][3:5] == ["", "From your own file"]
                  and bool(sky_l.guests["up"]) and any(g["id"] == "d2c" for g in sky_l.guests["groups"])
                  and all(u["g"] != "local" for u in sky_l.guests["up"]) and all(g["id"] != "local" for g in sky_l.guests["groups"])
                  and not any(w in guest_blob for w in ("CBERS 4A", "SATELIOT_8", "NOAA 29", "From your own file", '"local"')))
        finally: SC.urllib = keep_u
        # 3. places
        g = random.Random(1); far = 0
        for _ in range(20000): a, o = g.uniform(-90, 90), g.uniform(-180, 180); x, y = schema.to_grid(a, o, "grid"); far = max(far, abs(x - a), abs(y - o)); assert schema.to_grid(x, y, "grid") == [x, y]
        check("grid: every place becomes the centre of its 0.5 degree cell", far <= .2501 and schema.to_grid(51.5074, -0.1278, "grid") == [51.75, -0.25] == schema.to_grid(51.99, -0.49, "grid")); check("coarse and none", schema.to_grid(51.5074, -0.1278, "coarse") == [52.5, -2.5] and schema.to_grid(51.5, -0.1, "none") is None); check("poles and date line", schema.to_grid(90, 180, "grid") == [89.75, 179.75] and schema.to_grid(-90, -180, "coarse") == [-87.5, -177.5])
        # 4. what is in a report
        rows = [json.loads(l) for l in (R / "samples/demo_feed.jsonl").read_text().splitlines()]; rows = [{**r, "match": attribution.demo(r["sib1"]["enb_id"])} if r.get("sib1") else r for r in rows]; cfg.update(LAT=51.507412, LON=-0.127812, STATION_NAME="Test station \u00fc"); key = "0" * 31 + "1"; rep = federation.summary(cfg, rows, 1893456123, key); t = json.dumps(rep)
        check("report: valid, rounded, satellites counted", rep["station"]["grid"] == [51.75, -0.25] and rep["satellites"]["sib1"] > 0 and rep["satellites"]["names"] and rep["period"]["from"] == "2030-01-01T00:00Z"); check("report: no exact place, Doppler, area code, cell number, frame, delay, raw message or port", not any(w in t for w in ("51.507", "0.1278", "doppler", "tac", "cell_id", "frame", "delay", "raw", "hex", "port", "pci")))
        cfg["SHARE_LOCATION_PRECISION"] = "none"; r0 = federation.summary(cfg, rows, 0 + 1893456000, key); check("precision none: no place and no satellite names", r0["station"]["grid"] is None and "names" not in r0["satellites"]); cfg["SHARE_LOCATION_PRECISION"] = "grid"
        check("a token over plain http, credentialed/bad-port URL, corrupt key, and 0, 0 as a place are refused", refused(federation.base, "http://collector.example", "x") and refused(federation.base, "https://u:p" + "@c.example") and refused(federation.base, "https://localhost:99999") and refused(federation.Reporter, dict(cfg, AGGREGATOR_URL="https://c.example", LAT=0.0, LON=0.0), threading.Event()))
        kd = pathlib.Path(d) / "badkey"; kd.mkdir(); (kd / "station_key").write_text("not-hex\n"); check("corrupt station_key refused", refused(federation.station_key, kd))
        # 5. round trip
        C = collector.serve(port=0, db=d + "/c.sqlite3", token="secret", rate=1000); threading.Thread(target=C.serve_forever, daemon=True).start(); port = C.server_address[1]; url = "http://127.0.0.1:%d" % port; stop = threading.Event()
        cfg.update(AGGREGATOR_URL=url, AGGREGATOR_TOKEN="secret"); rp = federation.Reporter(cfg, stop, period=3600); [rp.add(r) for r in rows]; rp.send(1893456123); stop.set(); L = ask(port, "GET", "/api/v1/stations")[1]["stations"]; check("ingest, then stations", rp.status == "reported" and len(L) == 1 and [L[0]["lat"], L[0]["lon"]] == [51.75, -0.25] and L[0]["name"] == "Test station \u00fc" and L[0]["latest"]["satellites"]["sib1"] > 0)
        s3_stop = threading.Event(); s3_rp = federation.Reporter(cfg, s3_stop, period=3600); s3_rp.add(dict(type="health", chip="esp32s3")); s3_rp.add(dict(type="band", band="2400-2484", floor_db=40.0, control=None, external_excess_db=None)); s3_rep = federation.summary(cfg, s3_rp.rows, 1893456123, s3_rp.key); s3_stop.set(); check("reporter keeps ESP32-S3 chip health and omits uncontrolled bands", s3_rep["station"]["hardware"] == ["esp32-s3"] and s3_rep["bands"] == [])
        check("the station key is not shown", rp.key not in json.dumps(ask(port, "GET", "/api/v1/feed")[1]) + json.dumps(L)); check("the page reads the collector", federation.stations(url)[0]["name"] == "Test station \u00fc")
        auth = {"Authorization": "Bearer secret"}; post = lambda b, **h: ask(port, "POST", "/api/v1/ingest", b, **{**auth, **h})[0]; n0 = len(ask(port, "GET", "/api/v1/feed")[1]["reports"]); check("the same period twice counts once", post(json.dumps(dict(rep, station=dict(rep["station"], key=rp.key)))) == 202 and len(ask(port, "GET", "/api/v1/feed")[1]["reports"]) == n0)
        # 6. refusals
        check("no token, wrong token", post(t, Authorization="") == 401 and post(t, Authorization="Bearer secre") == 401); check("too large", post(b" " * (schema.MAX_BYTES + 1)) == 413 and post(b"{}", **{"Content-Length": "999999999999"}) == 413); check("not JSON, deep nesting, wrong encoding", [post(b) for b in (b"{", b"[" * 9000, b"\xff\xfe{}")] == [400] * 3)

        def mut(f): r = copy.deepcopy(rep); f(r); return json.dumps(r)
        M = {"exact coordinates": lambda r: r["station"].update(grid=[51.5074, -0.1278]), "a Doppler field": lambda r: r["satellites"].update(doppler_hz=100), "an unknown field": lambda r: r.update(ssid="x"), "a number that is text": lambda r: r["satellites"].update(sib1="1"), "true as a number": lambda r: r["satellites"].update(sib1=True), "NaN": lambda r: r["satellites"].update(best_sigma=float("nan")), "infinity": lambda r: r["satellites"].update(best_sigma=float("inf")), "a huge number": lambda r: r["satellites"].update(best_sigma=10 ** 400), "HTML in the name": lambda r: r["station"].update(name="<img src=x>"), "an exact time": lambda r: r["period"].update({"from": "2030-01-01T00:03:27Z"}), "invalid calendar date": lambda r: r["period"].update({"from": "2030-02-31T00:00Z"}), "boolean minutes": lambda r: r["period"].update(minutes=True), "duplicate bands": lambda r: r["bands"].append(copy.deepcopy(r["bands"][0])), "Unicode digits in the time": lambda r: r["period"].update({"from": "20\u0663\u0660-01-01T00:00Z"}), "names with a coarse place": lambda r: r["station"].update(precision="coarse", grid=[52.5, -2.5]), "a transmitting station": lambda r: r.update(rx_only=False), "a list instead of a report": None}
        for k, f in M.items(): check("refused: " + k, post(mut(f) if f else "[]") == 422)
        check("wrong path, wrong limit", ask(port, "GET", "/etc/passwd")[0] == 404 and ask(port, "GET", "/api/v1/feed?limit=9999")[0] == 400); check("still healthy, and nothing of all that was stored", ask(port, "GET", "/api/v1/health")[1]["ok"] and len(ask(port, "GET", "/api/v1/feed")[1]["reports"]) == n0)
        raw_s = socket.create_connection(("127.0.0.1", port), timeout=5); raw_s.sendall(b"POST /api/v1/ingest HTTP/1.1\r\nHost: 127.0.0.1\r\nAuthorization: Bearer secret\r\nContent-Length: 2\r\nContent-Length: 2\r\n\r\n{}"); dup_cl = raw_s.recv(64); raw_s.close()
        check("duplicate Content-Length refused", b"400" in dup_cl)
        C.store.db.execute("UPDATE stations SET key_hash=? WHERE id=?", (L[0]["id"] + "0" * 52, L[0]["id"])); C.store.db.commit()
        check("mismatched full key_hash refused with 403", post(json.dumps(dict(rep, station=dict(rep["station"], key=rp.key)))) == 403)
        C.rate = collector.Rate(2, cap=3); [C.rate.ok("10.0.0.%d" % i) for i in range(6)]; check("rate table bounded by LRU cap", len(C.rate.b) <= 3); check("rate limit", [post(t) for _ in range(3)][-1] == 429)
        # 7. bounded
        s = collector.Store(":memory:", days=1, most=50, stations=20); full = 0
        for i in range(200):
            q = copy.deepcopy(rep); q["station"]["key"] = "%032x" % (i % 30); q["period"]["from"] = "2030-01-0%dT%02d:%d0Z" % (1 + i // 144, i // 6 % 24, i % 6)
            try: s.add(q, now=1000.0 + 61 * i)
            except OverflowError: full += 1
        check("the store stays within its limits", s.db.execute("SELECT COUNT(*) FROM reports").fetchone()[0] <= 51 and len(s.list()) <= 20 and full > 0); s.swept = 0; s.sweep(1e6); check("old reports and stations are forgotten", s.list() == [] and s.feed(10) == []); s.db.close(); C.shutdown(); C.server_close(); C.store.db.close()
        old = d + "/old.sqlite3"; con = collector.sqlite3.connect(old); con.executescript("CREATE TABLE stations(id TEXT PRIMARY KEY, name TEXT, lat REAL, lon REAL, prec TEXT, hardware TEXT, first INT, last INT, reports INT); CREATE TABLE reports(seq INTEGER PRIMARY KEY AUTOINCREMENT, id TEXT, at INT, period TEXT, body TEXT, UNIQUE(id, period));"); con.execute("INSERT INTO stations VALUES(?, 'Old', 51.75, -0.25, 'grid', '[]', 1, 1, 1)", (L[0]["id"],)); con.commit(); con.close()
        ms = collector.Store(old); ms.add(dict(rep, station=dict(rep["station"], key=rp.key)), now=2000.0); kh = ms.db.execute("SELECT key_hash FROM stations WHERE id=?", (L[0]["id"],)).fetchone()[0]; ms.db.close()
        check("a database from before the key_hash column gets the column and the hash", kh is not None and len(kh) == 64)
        # 8. who sent a decode: a cell number is not a craft. The whole way, Sky.judge, Store, Sky.heard, pictures and both reports, under an invented sky whose craft have the names of real ones
        T = time.time() - 700; names = page.demo_constellation.text(T).replace("DEMOSAT-", "STARLINK-"); L0 = (51.51, -0.13)

        def station(*dwells, site=L0, slow=0.0, number=lambda c: int(c.name[9:])):
            """dwells: (seconds, craft, drift in Hz/s). slow: the clock of this computer is so much behind -> the page, its store, and the verdicts"""
            K = page.Sky({**cfg, "LAT": site[0], "LON": site[1]}, page.Store(), False, threading.Event()); K.craft = sky; page.P.set_site(*site)
            for at, c, drift in dwells: K.store.add(K.judge(dict(type="sat_detection", ts_utc=receiver.utc(T + at - slow), pci=number(c) % 504, mib_sigma=20.0, doppler_hz=700.0, drift_hz_s=drift, sib1=dict(enb_id=number(c), plmns=["001-01"], dci_1a_confirmed=True))))
            return K, [r["match"] for r in K.store.state()["sat_detection"]]
        sky = page.spacecraft.parse("d2c", names); page.P.set_site(*L0); el = lambda c, at: page.P.look(c.sat, T + at)[0]; up = [c for c in sky if el(c, 0) > 6 and el(c, 60) > 6][:5]; good = [(i, c, 60.0) for i, c in enumerate(up[:4])]; tiers = lambda V: [v["tier"] for v in V]
        K, V = station(*good, (5, up[4], 10.0)); check("craft: named when number, time and motion fit; from the third one on also outside this house", len(up) == 5 and tiers(V) == [attribution.PASS] * 2 + [attribution.MOVING] * 2 + [attribution.PASS] and V[3]["norad"] == up[3].norad)
        tower = up[4]; late = next(s for s in range(60, 1800, 20) if el(tower, s) < -1); again = next(s for s in range(late, 90000, 20) if el(tower, s) > 10)
        K2, W = station(*good, *((20 + s, tower, d) for s, d in ((0, 0.0), (10, 10.0), (20, -10.0))), (late, tower, 5.0), (again, tower, 0.0)); check("control, a ground tower with the operator code and the number of a craft: never more than 'the number fits', and nothing once that craft has set, not even at its next pass", tiers(W[4:]) == [attribution.PASS] * 3 + [attribution.CELL] * 2)
        check("control, wrong place (3,300 km), clock 10 minutes slow, cells numbered another way: no craft", all(attribution.MOVING not in tiers(station(*good, **k)[1]) for k in (dict(site=(81.0, -0.13)), dict(site=(51.51, 0.0 - 50.0)), dict(slow=600), dict(number=lambda c: int(sky[(sky.index(c) + 300) % len(sky)].name[9:])))))
        aged = lambda h: tiers(station(*((h * 3600 + i, c, 60.0) for i, c in enumerate([c for c in sky if el(c, h * 3600) > 6][:4])))[1]); check("control, orbital elements 73 h old (71 h are taken), or no place set: no craft", aged(71)[2:] == [attribution.MOVING] * 2 and set(aged(73)) == {attribution.CELL} == set(tiers(station(*good, site=(0.0, 0.0))[1])))
        H = lambda at: {n: h["tier"] for n, h in K.heard(T + 5 + at)[0].items()}; check("the sky shows a craft for less than 600 s after its decode, and never one from the future", H(1)[up[3].name] == "decoded" and H(1)[tower.name] == "carrier" and tower.name in H(599.9) and H(600) == {} == H(-6)); page.P.set_site(*L0)
        t = json.dumps([d for d in frame_render.scene(K2.store.state(), None, T + 60)["decodes"]]); check("pictures name craft, not the tower", up[3].name in t and tower.name not in t)
        rows = K2.store.state()["sat_detection"]; cfg["SHARE_LOCATION_PRECISION"] = "grid"; check("report to a collector: the same", federation.summary(cfg, rows, T, key)["satellites"]["names"] == sorted(c.name for c in up[2:4]))
        st = threading.Event(); st.set(); m = member_sender.Sender(pathlib.Path(d) / "none", None, st); m.enabled_file, m.first_full, m.chip, m.health = True, 0, "esp32c6", "receiving"; now_ = time.time; time.time = lambda: T + 60
        try: [m.observe(r) for r in rows if page.when(r["ts_utc"]) <= T + 60]
        finally: time.time = now_
        both = dict(sample_window="2026-12-31T12:40:00Z", coincidences=[dict(catalog_id=i, stations=[dict(label="Station %d" % k) for k in range(n)]) for i, n in ((50001, 3), (50002, 2), (50003, 4))]); slot = int(page.when(both["sample_window"])) // 600 - 1
        check("satellites that other public stations reported in the same ten minutes: only those of our own report of that window, and we do not count ourselves", [member_sender.agreeing(both, {slot: [50001, 50002], slot - 1: [50003]}, own) for own in (True, False)] == [{50001: [2, slot], 50002: [1, slot]}, {50001: [3, slot], 50002: [2, slot]}] and member_sender.agreeing(dict(sample_window=None, coincidences=[]), {slot: [50001]}, True) == {})
        C = {n: s for w in m.windows.values() for n, s in w[2].items()}; q = m.report(1, 3, 7, C, T + 60); check("public ListenToSpace report: version 6, its exact fields, only catalogue numbers of craft that passed", q == {"v": 6, "visibility": "public", "rx_only": True, "slot": 1, "dwells": 3, "detections": 7, "catalog_ids": sorted(c.norad for c in up[2:4])} and m.report(1, 3, 7, {}, T)["catalog_ids"] == [])
        # Up to 32 craft per window, the latest ones, and never more than detections. The records carry what must stay home.
        def window_of(n, grid=None, **more):
            st6 = threading.Event(); st6.set(); m6 = member_sender.Sender(pathlib.Path(d) / "none", grid, st6, lambda n, ts: 10.0, **more); s6 = int(T) // 600
            m6.enabled_file, m6.first_full, m6.chip, m6.health = True, s6, "esp32c6", "receiving"; now_ = time.time; time.time = lambda: s6 * 600 + 590.0
            try:
                m6.observe(dict(type="sat_dwell", ts_utc=receiver.utc(s6 * 600 + 1.0)))
                for i in range(n):      # the higher the catalogue number, the earlier it was heard
                    m6.observe(dict(type="sat_detection", ts_utc=receiver.utc(s6 * 600 + 580.0 - i), pci=377, sfn=611, doppler_hz=4321.5, delay_us=2468.5, mib_sigma=30.0, pbch=40,
                                    sib1=dict(dci_1a_confirmed=True, enb_id=87654, tac=54321, cell_id=22439424, plmns=["440-55"]), match=dict(tier=attribution.MOVING, norad=60000 + i, el=33.3)))
            finally: time.time = now_
            return m6, s6, m6.windows[s6]
        def sent(n, grid=None, detections=None, **more):
            m6, s6, (looks, heard, C6, _) = window_of(n, grid, **more); return m6.report(s6, looks, heard if detections is None else detections, C6, (s6 + 1) * 600 + 5.0)
        BASE = {"v", "visibility", "rx_only", "slot", "dwells", "detections", "catalog_ids"}; CELL = {"grid", "sib1_per_10_dwells", "bands_db", "high_db", "ant_db", "clock_ok"}
        for grid, fields in ((None, BASE), ("FM18", BASE | CELL)):
            name = "with" if grid else "without"; full = [sent(n, grid) for n in (15, 32)]; capped, fewer, none_ = sent(35, grid), sent(35, grid, 20), sent(35, grid, 0)
            check("%s a cell: 15 and 32 named craft all leave" % name, [q["catalog_ids"] for q in full] == [list(range(60000, 60015)), list(range(60000, 60032))])
            check("%s a cell: 35 craft are cut to the latest 32, and never more than detections" % name, capped["detections"] == 35 and capped["catalog_ids"] == list(range(60000, 60032)) and fewer["catalog_ids"] == list(range(60000, 60020)) and none_["catalog_ids"] == [])
            check("%s a cell: exact fields, no cell number, Doppler, delay, frame number or network code" % name, all(set(q) == fields and q["v"] == 6 and q["visibility"] == "public" and q["rx_only"] is True and q.get("grid") == grid
                  and not re.search(r"pci|sfn|doppler|delay|enb|tac|cell|plmn|440-55|4321|2468|87654|54321|22439424", json.dumps({k: v for k, v in q.items() if k != "slot"})) for q in (*full, capped, fewer, none_)))
        check("a history adds only the consent to it, and only with a cell", sent(15, "FM18", history=True) == {**sent(15, "FM18"), "history": True} and sent(15, history=True) == sent(15) and "history" not in sent(15, "FM18"))
        # a ground tower of another network that shares the cell number of a moving craft must not take over its verdict, hide it from the sky or keep it in the report; a quiet moment of the craft itself changes nothing
        K3 = page.Sky({**cfg, "LAT": L0[0], "LON": L0[1]}, page.Store(), False, threading.Event()); K3.craft = sky; page.P.set_site(*L0)
        st3 = threading.Event(); st3.set(); m3 = member_sender.Sender(pathlib.Path(d) / "none", None, st3); m3.enabled_file, m3.first_full, m3.chip, m3.health = True, 0, "esp32c6", "receiving"
        now_ = time.time
        try:
            time.time = lambda: T + 126
            for at, c, drift, plmn in ((0, up[0], 60.0, "310-260"), (1, up[1], 60.0, "310-260"), (2, up[2], 60.0, "310-260"), (30, up[2], 10.0, "310-260"), (125, up[2], 0.0, "311-480")):
                rec = K3.judge(dict(type="sat_detection", ts_utc=receiver.utc(T + at), fc_mhz=1992.5, pci=int(c.name[9:]) % 504, mib_sigma=20.0, pbch=40, doppler_hz=700.0 if drift else 0.0, drift_hz_s=drift, sib1=dict(enb_id=int(c.name[9:]), plmns=[plmn], dci_1a_confirmed=True)))
                K3.store.add(rec); m3.observe(rec)
        finally: time.time = now_
        M3 = [r["match"]["tier"] for r in K3.store.state()["sat_detection"]]
        C3 = {n: s for w in m3.windows.values() for n, s in w[2].items()}
        check("a still tower of another network with the number of a craft: number and time fit, never more, and it does not count as another look at the craft; the craft keeps its name through a quiet look", M3 == [attribution.PASS, attribution.PASS, attribution.MOVING, attribution.MOVING, attribution.PASS] and K3.heard(T + 126)[0][up[2].name]["tier"] == "decoded" and list(C3) == [up[2].norad] and abs(C3[up[2].norad] - T - 30) < 1)
        known = [K3.judge(dict(type="sat_detection", ts_utc=receiver.utc(T + 126), fc_mhz=1992.5, pci=int(up[3].name[9:]) % 504, mib_sigma=20.0, pbch=40, doppler_hz=700.0, drift_hz_s=60.0, drift_error_hz_s=e, sib1=dict(enb_id=int(up[3].name[9:]), plmns=["310-260"], dci_1a_confirmed=True)))["match"]["tier"] for e in (20, 5, None)]
        check("a drift of 60 Hz/s that is known only to 20 shows no motion; known to 5, or from a decoder that does not say, it does", known == [attribution.PASS, attribution.MOVING, attribution.MOVING])
        # agreement with the sky: one vote for each cell number, however many networks and carriers it is heard on
        K4 = page.Sky({**cfg, "LAT": L0[0], "LON": L0[1]}, page.Store(), False, threading.Event()); K4.craft = sky; page.P.set_site(*L0)
        st4 = threading.Event(); st4.set(); m4 = member_sender.Sender(pathlib.Path(d) / "none", None, st4); m4.enabled_file, m4.first_full, m4.chip, m4.health = True, 0, "esp32c6", "receiving"
        now_ = time.time
        try:
            time.time = lambda: T + 10
            for at, plmn, fc, drift in ((0, "310-260", 1992.5, 0.0), (1, "311-480", 1993.5, 0.0), (2, "310-410", 1994.5, 60.0)):
                rec = K4.judge(dict(type="sat_detection", ts_utc=receiver.utc(T + at), fc_mhz=fc, pci=int(up[0].name[9:]) % 504, mib_sigma=20.0, pbch=40, doppler_hz=700.0, drift_hz_s=drift, sib1=dict(enb_id=int(up[0].name[9:]), plmns=[plmn], dci_1a_confirmed=True)))
                K4.store.add(rec); m4.observe(rec)
        finally: time.time = now_
        last4 = K4.store.state()["sat_detection"][-1]["match"]; C4 = {n: s for w in m4.windows.values() for n, s in w[2].items()}
        check("one cell number on three networks and carriers is one vote, not three: nothing is named and nothing reported", last4["tier"] == attribution.PASS and last4["agree"] == [1, 1] and m4.report(1, 3, 3, C4, T + 10)["catalog_ids"] == [])
        # privacy & block sealing of the numbers on reception: bands_db uses cell-centre elevation e (invariant to private r['match']['el']), ignores NaN/inf mib_sigma, and sealed 4 h blocks ignore late emits
        b0 = (int(T) // 600 // 24) * 24; t_end = (b0 + 24) * 600; res5 = []
        for ant_el in (5.0, 20.0):
            st5 = threading.Event(); st5.set(); m5 = member_sender.Sender(pathlib.Path(d) / "none", "FM18", st5, lambda n, ts: 10.0)
            m5.enabled_file, m5.first_full, m5.chip, m5.health = True, b0, "esp32c6", "receiving"
            now_ = time.time
            try:
                for k_sl in range(12):
                    ts_k = (b0 + k_sl) * 600 + 10.0; time.time = lambda t_=ts_k: t_
                    m5.observe(dict(type="sat_dwell", ts_utc=receiver.utc(ts_k)))
                    m5.observe(dict(type="sat_detection", ts_utc=receiver.utc(ts_k), mib_sigma=30.0, pbch=40, sib1=dict(dci_1a_confirmed=True), match=dict(tier=attribution.MOVING, norad=50101, el=ant_el)))
                m5.observe(dict(type="sat_detection", ts_utc=receiver.utc((b0 + 11) * 600 + 11.0), mib_sigma=float("nan"), pbch=40, sib1=dict(dci_1a_confirmed=True), match=dict(tier=attribution.MOVING, norad=50101, el=ant_el)))
                m5.accepted_slot = b0 + 22; r_sealed = m5.report(b0 + 23, 12, 12, {50101: t_end - 10}, t_end + 2.0)
                time.time = lambda: t_end + 10.0
                m5.observe(dict(type="sat_detection", ts_utc=receiver.utc(t_end - 10.0), mib_sigma=120.0, pbch=40, sib1=dict(dci_1a_confirmed=True), match=dict(tier=attribution.MOVING, norad=50101, el=ant_el)))
                m5.accepted_slot = b0 + 23; r_after = m5.report(b0 + 24, 1, 1, {50101: t_end + 5}, t_end + 610.0)
                res5.append((r_sealed["v"], r_sealed["bands_db"], r_after["bands_db"]))
            finally: time.time = now_
        check("reception: bands_db invariant to private antenna elevation, ignores NaN, and sealed 4 h block ignores late emit", res5[0] == res5[1] and res5[0][0] == 6 and res5[0][1] == res5[0][2] and res5[0][1][0] is not None and res5[0][1][1:] == [None, None])
finally:
    socket.socket.connect = connect
print("PASS" if not bad else "%d FAILED: %s" % (len(bad), bad)); sys.exit(bool(bad))

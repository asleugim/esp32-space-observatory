"""Offline tests for the eight prediction-only Elveo spacecraft. SPDX-License-Identifier: GPL-3.0-only"""
import io
import os
from pathlib import Path
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch
from urllib.error import HTTPError

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "observatory"))
import server

sc = server.spacecraft
HEADER = ("OBJECT_NAME,OBJECT_ID,EPOCH,MEAN_MOTION,ECCENTRICITY,INCLINATION,RA_OF_ASC_NODE,"
          "ARG_OF_PERICENTER,MEAN_ANOMALY,EPHEMERIS_TYPE,CLASSIFICATION_TYPE,NORAD_CAT_ID,"
          "ELEMENT_SET_NO,REV_AT_EPOCH,BSTAR,MEAN_MOTION_DOT,MEAN_MOTION_DDOT\n")
FAMILIES = (
    [(55046, "LYNK TOWER 3"), (55034, "LYNK TOWER 4"), (59121, "LYNK TOWER 5"), (59123, "LYNK TOWER 6")],
    [(69004, "GEN1A-1"), (69005, "GEN1A-2")],
    [(52157, "OMNI-L1"), (52771, "OMNI-L2")],
)


def response(rows):
    # Invented orbit shared by all fixtures so their rise and set coincide.
    body = HEADER + "".join(f"{name},2026-001A,2027-01-01T00:00:00,15.3,.001,53,24,"
                            f"28,90,0,U,{number},999,42,.0001,.00001,0\n" for number, name in rows)
    return io.BytesIO(body.encode("ascii"))


class ElveoTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = folder.name
        self.cache = Path(self.folder, "elveo.tle")
        feeds = [response(FAMILIES[0] + [FAMILIES[0][0], (52162, "LYNK TOWER 1"), (55555, "LYNK TOWER 3")]),
                 response(FAMILIES[1]), response(FAMILIES[2])]
        with patch.object(sc.urllib.request, "urlopen", side_effect=feeds) as fetch, patch.object(sc.time, "sleep"):
            self.craft = sc.catalogue(self.folder, groups=("elveo",))
        self.assertEqual([call.args[0].full_url for call in fetch.call_args_list],
                         [sc.URL % q for q in ("NAME=LYNK", "NAME=GEN1A", "NAME=OMNI-L")])

    def test_members_and_cache(self):
        self.assertCountEqual([(c.norad, c.name) for c in self.craft], sum(FAMILIES, []))
        with patch.object(sc.urllib.request, "urlopen", side_effect=AssertionError("fresh cache")):
            self.assertEqual(len(sc.fetch("elveo", self.folder)), 8)
        before = self.cache.read_bytes()
        for bad in (io.BytesIO(b"truncated"), io.BytesIO(HEADER.encode() + b"GEN1A-1,broken\n"),
                    OSError("offline"), HTTPError("https://example.invalid", 429, "busy", {}, None)):
            os.utime(self.cache, (1, 1))
            with patch.object(sc.time, "sleep"), patch.object(sc.urllib.request, "urlopen",
                    side_effect=[response(FAMILIES[0]), bad]) as fetch:
                self.assertEqual(len(sc.fetch("elveo", self.folder, lambda *args: None)), 8)
                self.assertEqual(fetch.call_count, 2)
                self.assertEqual(self.cache.read_bytes(), before)
        self.assertGreater(sc.pause(self.folder), 0)

    def test_predicted_sky(self):
        server.P.set_site(0, 0)
        sky = server.Sky({"LAT": 0, "LON": 0}, server.Store(), False, threading.Event())
        sky.craft = self.craft
        sat = self.craft[0].sat
        times = range(int(sat.epoch), int(sat.epoch) + 86400, 60)
        high = next(t for t in times if server.P.look(sat, t)[0] > 20)
        low = next(t for t in times if server.P.look(sat, t)[0] < -20)
        sky.look(high)
        self.assertEqual(len(sky.now["up"]), 8)
        self.assertEqual(len(sky.guests["up"]), 8)
        for craft in sky.now["up"]:
            self.assertEqual(craft["g"], "elveo")
            self.assertIsNone(craft["heard"])
            self.assertIsNone(craft["dop"])
            self.assertGreater(craft["km"], 0)
            self.assertTrue(craft["trk"])
            card = sky.now["craft"][craft["name"]]
            self.assertEqual(card[3], "Elveo Mobile")
            self.assertTrue(card[4].startswith(("Lynk", "Omnispace Spark")))
        self.assertTrue(all("dop" not in c and "km" not in c for c in sky.guests["up"]))
        self.assertEqual(sky.above(high), [])
        match = server.attribution.judge(sat.norad, high, 50, [], self.craft, server.P.look)
        self.assertEqual(match["tier"], server.attribution.CELL)
        self.assertIsNone(match["name"])
        sky.look(low)
        self.assertFalse(sky.now["up"])
        for age in (72 * 3600 + 1, -4 * 3600 - 1):
            # Hold the viewing instant and orbit fixed, change only the age metadata.
            sky.skip.clear()
            for c in self.craft:
                c.sat.epoch = high - age
            with patch.object(server.P.Sat, "rv", side_effect=AssertionError("expired orbit propagated")):
                sky.look(high)
            self.assertFalse(sky.now["up"])

    def test_partial_update_and_ast_control(self):
        os.utime(self.cache, (1, 1))
        feeds = [response(FAMILIES[0][1:]), response(FAMILIES[1]), response(FAMILIES[2])]
        with patch.object(sc.urllib.request, "urlopen", side_effect=feeds), patch.object(sc.time, "sleep"):
            updated = sc.catalogue(self.folder, groups=("elveo",))
        self.assertCountEqual([c.norad for c in updated], [c.norad for c in self.craft])
        self.assertEqual(self.cache.read_text().count("\n1 "), 8)
        feeds = [response([(30001, "IRIDIUM 101")]), response([(30002, "GLOBALSTAR M001")]),
                 response([(100240, "SPACEMOBILE-013"), (53807, "BLUEWALKER-3")])]
        with patch.object(sc.urllib.request, "urlopen", side_effect=feeds), patch.object(sc.time, "sleep"):
            others = sc.catalogue(self.folder, groups=("com",))
        self.assertEqual([c.norad for c in others], [30001, 30002, 100240, 53807])
        self.assertEqual([c.operator for c in others], ["Iridium", "Globalstar", "AST SpaceMobile", "AST SpaceMobile"])
        self.assertEqual([c.type for c in others[-2:]], ["BlueBird", "BlueWalker 3 test satellite"])


if __name__ == "__main__":
    unittest.main()

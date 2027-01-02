#!/bin/sh
# test_repo.sh [--words FILE]: everything that can be checked without hardware. Needs gcc, make, python3 with numpy and pyserial; about 15 minutes on one core, a little over half of that on two or more.
# Works on a copy in a temporary folder, so the repository stays clean. Opens no serial port of a real device; the only network traffic is on 127.0.0.1.
# From step 5 on, two steps run at a time. test_live_path.py alone takes about half of the time, so more would gain little, and on a busy computer the tests then run into their own time limits. TEST_JOBS=N: N at a time.
# --words: your private word list for privacy_audit.py, kept outside the repository. Copyright (C) 2026 Keven Crick. SPDX-License-Identifier: GPL-3.0-only
set -eu
words=
case $# in
  0) ;;
  2) [ "$1" = --words ] || { echo "usage: scripts/test_repo.sh [--words FILE]" >&2; exit 2; }
     words=$(cd "$(dirname "$2")" && pwd)/$(basename "$2") ;;
  *) echo "usage: scripts/test_repo.sh [--words FILE]" >&2; exit 2 ;;
esac
root=$(cd "$(dirname "$0")/.." && pwd); tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT; trap 'exit 130' INT; trap 'exit 143' TERM; w=$tmp/repo; mkdir "$w"
jobs=$(nproc); [ "$jobs" -le 2 ] || jobs=2; jobs=${TEST_JOBS:-$jobs}
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 TMPDIR="$tmp"
unset AGGREGATOR_URL AGGREGATOR_TOKEN NETWORK_VIEW_URL LAT LON REGION OBSERVATORY_REGION OBSERVATORY_HOST OBSERVATORY_PORT SAT_FREQ_MHZ SAT_FREQS_MHZ SKIP_BANDS ALLOW_WEB_ORIGIN SHARE_LISTENTOSPACE_PUBLIC SHARE_COARSE_GRID SHARE_RECEPTION_HISTORY SHARE_GNSS_SATELLITES SHARE_SIRIUSXM CLOCK_PPM DATA_DIR SERIAL_PORT HTTP_HOST HTTP_PORT MAX_DIE_C ANTENNA ADDONS GNSS_PORT GNSS_BAUD ALT_KM SHARE_LOCATION_PRECISION STATION_NAME 2>/dev/null || true
(cd "$root" && tar cf - --exclude=.git --exclude=./.venv --exclude=.venv --exclude=./build --exclude=./data --exclude=.env --exclude=./config.json --exclude=__pycache__ --exclude='*.so' --exclude=c6_live_det --exclude=c6_band_det --exclude=./decoders/nr_sync --exclude=./decoders/tower_sib1 --exclude='rx_host*' .) | (cd "$w" && tar xf -)
cd "$w"; n=0; step() { n=$((n + 1)); echo; echo "[$n] $*"; }

step "checksums"; if [ -f SHA256SUMS ]; then sha256sum --quiet --strict -c SHA256SUMS; fi; echo PASS
step "privacy"; if [ -n "$words" ]; then python3 scripts/privacy_audit.py --need-words --words "$words"; else python3 scripts/privacy_audit.py; fi
step "no transmit call in the sources"
if grep -rnE 'esp_wifi_80211_tx|esp_wifi_connect|esp_now_send|esp_ble_gap_start_adv|ble_gap_adv_start|esp_ble_gap_ext_adv_start|ble_gap_ext_adv_start|esp_ieee802154_transmit|esp_phy_(wifi|ble|802154)_tx|tx_contin_en|WIFI_MODE_(STA|AP)|hackrf_transfer|rpitx|furi_hal_subghz_(tx|start_async_tx|write_packet)|subghz_(devices_(set_tx|start_async_tx)|transmitter_)|subghz (tx|chat)|tx_from_file|tx_carrier|CC1101_STROBE_STX|cc1101_switch_to_tx' --include='*.c' --include='*.h' --include='*.S' --include='*.py' --include='*.patch' --exclude=firmware_tx_audit.py .; then exit 1; fi; echo PASS
step "C decoders: gcc -O2 -Wall, 0 errors"; make -s -C decoders CFLAGS="-O2 -std=gnu11 -ffast-math -Wall" 2> "$tmp/cc.log" || { cat "$tmp/cc.log"; exit 1; }; grep -c 'error:' "$tmp/cc.log" && exit 1; echo "PASS ($(grep -c 'warning:' "$tmp/cc.log" || true) style warnings, $(grep 'warning:' "$tmp/cc.log" | grep -vcE 'misleading-indentation|missing-braces' || true) others)"

# These need the decoders, but not each other
run() { n=$(($1 - 1)); case $1 in
5) step "decoders on the synthetic recordings, with negative controls"; python3 tests/check_decoders.py ;;
6) step "live receiver against a synthetic board on a pseudo terminal"; python3 tests/test_live_path.py 2 ;;
7) step "standalone C cell-reader library (lib/), unit tests + ASan/UBSan"; make -s -C lib test && make -s -C lib sanitize && make -s -C lib clean ;;
8) step "page, network client and collector"; python3 tests/test_elveo.py && python3 tests/test_network.py ;;
9) step "Australia (AU) preset and carrier register"; python3 tests/test_au_preset.py ;;
10) step "4G tower crystal auto-calibration and Doppler attribution"; python3 tests/test_attribution_cal.py ;;
11) step "Band 3: tuning below 1842 MHz, channel numbers, SIB1, the UK satellite frequency"; python3 tests/test_band3.py ;;
12) step "multi-band SAT_FREQS_MHZ rotation, Windows compat/security and opt-in FS_NO_RF_SWITCH"; python3 tests/test_multiband_win_compat.py ;;
13) step "local-only drive-test CLI against synthetic board, mock gpsd, NMEA and negative controls"; python3 tests/test_drive_test.py ;;
14) step "before/after experiment comparison stats, privacy controls, CLI and local-only HTTP export"; python3 tests/test_compare.py ;;
15) step "positioning: an invented receiver in London, and the control"; python3 positioning/demo.py > "$tmp/pos1.out"; tr -d '\n ' < "$tmp/pos1.out"; echo; python3 positioning/demo.py --shuffle > "$tmp/pos2.out"; tr -d '\n ' < "$tmp/pos2.out"; echo ;;
16) step "2 MS/s SDIO: firmware core, driver link, reader and verifier with damaged streams"; sh sdio-sdr/tests/run_all.sh > "$tmp/sdio.out" || { cat "$tmp/sdio.out"; exit 1; }; grep -vE '^PASS|^ ' "$tmp/sdio.out" || true; make -s -C sdio-sdr/pi5_sdio_driver reader ;;
17) step "add-on input, and the Flipper Zero bridge against a synthetic one"; echo '{"model":"Test sensor","freq":433.92,"temperature_C":21.5}' | DATA_DIR="$tmp/d" python3 observatory/addon_pipe.py rtlsdr; grep -q '"title": "Test sensor"' "$tmp/d/addons/rtlsdr.jsonl"; echo PASS; python3 tests/test_flipper.py ;;
18) step "printable parts are closed"; python3 - <<'P'
import glob, zipfile, numpy as np
for f in sorted(glob.glob("hardware/reflector/stl/*.stl")):
    b = open(f, "rb").read(); t = np.frombuffer(b, np.dtype([("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")]), offset=84); _, i = np.unique(np.round(t["v"].reshape(-1, 3).astype(float), 5) + 0.0, axis=0, return_inverse=True); e = np.sort(np.stack([i.reshape(-1, 3)[:, [k, (k + 1) % 3]] for k in range(3)]).reshape(-1, 2), axis=1); assert (np.unique(e, axis=0, return_counts=True)[1] == 2).all(), f
assert len(glob.glob("hardware/reflector/stl/*.stl")) == 9 and all(zipfile.ZipFile(f).testzip() is None for f in glob.glob("hardware/reflector/3mf/*.3mf")); print("PASS")
P
;;
19) step "the firmware patch applies to ESP-SDR 3ab3b65b"; git clone -q "$ESP_SDR_REPO" "$tmp/s"; git -C "$tmp/s" checkout -q 3ab3b65b; git -C "$tmp/s" apply --check "$w/firmware/esp-sdr-3ab3b65b.patch"; echo PASS ;;
esac; }
last=18; [ -z "${ESP_SDR_REPO:-}" ] || last=19

# A lane runs one step after the other, each that no other lane has taken yet (mkdir works only once), until one fails. A step is a shell of its own with a log of its own, and only if it went through there is a step-N.ok.
lane() {
  i=4; while [ $i -lt $last ] && [ ! -e "$tmp/failed" ]; do
    i=$((i + 1)); mkdir "$tmp/step-$i" 2> /dev/null || continue
    (run $i) > "$tmp/step-$i.log" 2>&1 & if wait $!; then : > "$tmp/step-$i.ok"; echo "[$i] done"; else : > "$tmp/failed"; echo "[$i] FAILED"; fi
  done
}
# Ctrl+C does not reach what runs in the background, so all of it has to be ended before the folder can go: the lanes and whatever they have started, found by their parents. The process group may hold others, which are none of our business.
ours() { ps -A -o pid= -o ppid= | awk -v lanes="$lanes" 'BEGIN { split(lanes, l); for (i in l) own[l[i]] } { up[$1] = $2 } END { for (p in up) { for (q = p; q in up && !(q in own); ) q = up[q]; if (q in own) print p } }' | sort; }
stop() {
  trap '' INT TERM; was=
  while now=$(ours); [ "$now" != "$was" ]; do kill -STOP $now 2> /dev/null || true; was=$now; done      # hold them first, then none can start another one meanwhile
  kill $was 2> /dev/null || true; kill -CONT $was 2> /dev/null || true; wait; exit $1
}
lanes=
trap 'stop 130' INT; trap 'stop 143' TERM
echo; echo "Steps 5 to $last, $jobs at a time. Their logs follow in order."
k=0; while [ $k -lt "$jobs" ]; do k=$((k + 1)); lane & lanes="$lanes $!"; done; wait

bad= not=; i=4; while [ $i -lt $last ]; do
  i=$((i + 1)); [ -e "$tmp/step-$i.log" ] || { not="$not [$i]"; continue; }
  cat "$tmp/step-$i.log"; [ -e "$tmp/step-$i.ok" ] || bad="$bad [$i]"
done
[ -z "$bad$not" ] || { echo; echo "FAILED:$bad${not:+, not run:$not}"; exit 1; }
echo; echo "ALL $last STEPS PASS on $(uname -m)"

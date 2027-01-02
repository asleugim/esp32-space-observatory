# ESP32 Space Observatory

**A $6 ESP32-C6, a sticker antenna and a window are enough to hear Starlink Direct to Cell satellites, where a mobile carrier offers that service.** One board without an amplifier decodes what these satellites broadcast to ordinary phones from 360 km up. Everywhere else it still finds the phone towers, Bluetooth and Wi-Fi around you, and in North America satellite radio at 2.33 GHz. This repository has the receive-only firmware, the decoders, and a live page with the sky above you.

**It only listens to what is public:** radio energy, and the unencrypted broadcasts that every cell sends to all phones (MIB, SIB1), which any cellular scanner can see. **It cannot decode phone calls, messages or other private traffic,** which are encrypted.

This project has no coin or token. Any that uses its name or links here isn't ours.

![The page in demo mode](docs/demo.png)
*Demo mode. Every signal and satellite in this picture is synthetic.*

| You want to | You need | Start here |
|---|---|---|
| see the page | Python 3.11 or newer, no hardware | [Try it now](#try-it-now-without-hardware) |
| build your first station (plain words, UK & US) | a XIAO ESP32-C6, U.FL antenna, Raspberry Pi, Linux or Mac | [First station guide](docs/FIRST_STATION.md) |
| receive Starlink Direct to Cell yourself | an ESP32-C6 ($7 to $10 of parts) or an ESP32-S3, in a country with Direct to Cell | [Can I hear satellites where I live?](#can-i-hear-satellites-where-i-live), then [What you need](#what-you-need) |
| see the phone networks, Bluetooth and Wi-Fi around you | an ESP32-C6 or an ESP32-S3 | [C6 or S3?](#esp32-c6-or-esp32-s3) |
| find the best place for an antenna | any of these boards | [Aim an antenna](docs/OPTIONAL_HARDWARE.md#aim-an-antenna), then [compare before and after](docs/EXPERIMENTS.md) |
| look up what flies over you, and who hears it | only a browser | [ListenToSpace.com](https://listentospace.com/) |
| get unstuck | | [If something goes wrong](firmware/README.md#if-something-goes-wrong), or [ask](https://github.com/Keven-Crick/esp32-space-observatory/issues/new/choose) |

**Receive only, permanently.** No release will ever add a way to transmit. The sources are searched for transmit calls before every release, every C6 and S3 image is audited when it is built, and the software stops if the running firmware ever counts an attempt. [What is checked, and what that cannot show](SECURITY.md#permanent-receive-only-policy--what-every-release-checks).

**Built on [ESP-SDR](https://github.com/ESPARGOS/esp-sdr) by Florian Euchner / ESPARGOS and contributors** (GPL-3.0-or-later, commit `3ab3b65b`). They found the undocumented path that hands the raw radio samples of an ESP32 to its CPU, and wrote the receive-only firmware that this project extends. [What is theirs, what is ours](firmware/README.md).

## New in v1.7.1
- **Three times as many snapshots where USB was slow:** an ESP32-S3 sends 47 per second to a PC with an AMD USB controller instead of 15, with [new firmware](#2-flash-it-at-0x0). Does your page show 40 or more (ESP32-C6), or 45 or more (ESP32-S3)? Then you need not flash.
- **Much faster decoders,** without new firmware: they take a quarter to half of the time. In one night on a fast laptop they named as many satellites as before, and read the names of phone masts nearly twice as often. A Raspberry Pi should also gain satellites: with synthetic ones, a Pi 5 named 14 and 17 percent more cells, and something like a Pi 4 70 percent more.
- **Fewer satellites turn green by chance,** weak phone masts get their name more often, and a place without any mast no longer costs a long search at every start.
- **An ESP32-S3 works with [SDR++](docs/SDR_PROGRAMS.md),** with the new firmware: it receives without a break between 2204 and 2804 MHz. It is not for the satellites.
- **The steps for a Mac have been run,** and all three satellite networks of Japan have been received. Thanks to [Shigerx](https://github.com/Shigerx) for both.

[Everything that is new, and who should flash](docs/RELEASE_NOTES_v1.7.1.md)

## New in v1.7.0
- **About twice as many satellite cells read per minute,** measured with the new firmware at a window in the US: 7.7 instead of 3.5 on a C6, and 6.7 instead of 3.2 on an S3. Without flashing it was about 1.4 times as many, in a test with invented satellites. One satellite has several cells: different satellites rose by about a quarter on both boards.
- **A page that answers three questions,** on a laptop and on a phone: what am I hearing right now, what is new since yesterday, and how can I receive better. "How do we know?" shows the evidence for every satellite.
- **[Aim an antenna](docs/OPTIONAL_HARDWARE.md#aim-an-antenna) while you hold it:** one number, about ten times a second, with sound if you like. No extra hardware.
- **[New firmware](#2-flash-it-at-0x0):** up to half again as many snapshots per second. On our laptop a C6 sends 42 and an S3 47. An ESP32-S3 takes the same file now, whichever USB socket it has, and in Chrome ours had it 8 seconds after the port was chosen.
- **Satellites that were missed before:** those up to 10.4 kHz off the expected frequency instead of 6, thanks to [@asleugim](https://github.com/asleugim), and those at places that have only weak phone towers.
- **An ESP32-S3 can do more:** share its satellites publicly, prove satellite radio without an antenna switch, and read a [GPS module on five wires](docs/GPS_MODULE.md) that measures its crystal every second.
- **GPS, Galileo, GLONASS, BeiDou and QZSS** next to Starlink, heard by an optional [GPS module](docs/OPTIONAL_HARDWARE.md#gps-module), not by the ESP32.
- **Kinder to a Raspberry Pi:** the observatory writes about 0.3 GB a day to its SD card instead of 16. Older models, imitated on a Pi 5, read more satellite cells than before, too.
- **Safer to show around:** what TV, kiosk and photo frames show can tell your area, but no longer the place of your antenna. And there is a picture made for sharing.
- **More on [ListenToSpace.com](https://listentospace.com/), if you want it:** the satellites of your GPS module, SiriusXM, and your days on the [reception map](https://listentospace.com/#map).
- **Coming next, 9 and 10 January 2027 (UTC): 48 hours, one sky.** Everybody who shares a station listens at the same time, and [ListenToSpace.com](https://listentospace.com/#experiment) adds up what these stations hear ([how to share yours](docs/JOIN_LISTENTOSPACE.md)).
- **Planned for v1.8.0: [phone towers at 700 and 850 MHz](#towers-at-700-and-850-mhz),** with an ordinary ESP32-C6. One tower at 751 MHz has already been read in our lab.
- **Heard in Australia,** still with v1.6.23: 106 satellites in one night, indoors, with the antenna on the board ([#39](https://github.com/Keven-Crick/esp32-space-observatory/issues/39)).

[Everything that came with v1.7.0](docs/RELEASE_NOTES_v1.7.0.md)

## Try it now, without hardware
```bash
git clone https://github.com/Keven-Crick/esp32-space-observatory.git && cd esp32-space-observatory
python3 observatory/server.py --demo
```
Open http://127.0.0.1:8080/. This needs `git` and Python 3.11 or newer, and nothing else, on Linux, macOS or a Raspberry Pi. On a Mac, Apple's `python3` may be older: `brew install python` brings a newer one. On a Raspberry Pi without a desktop, type `sudo apt install -y git` first, and [open the page from your laptop](docs/FIRST_STATION.md#try-demo-mode-no-board-needed). The [decoders](decoders/README.md) run on synthetic recordings, too.

## ESP32-C6 or ESP32-S3?
**Both receive the satellites. For a first station take the C6:** everything was made for it, its antenna switch shows whether a signal really comes through the antenna, and it tunes further down, which the UK needs. **An S3** sends a few more snapshots per second, and you can add a [GPS module on five wires](docs/GPS_MODULE.md).

| | ESP32-C6 (Seeed XIAO) | ESP32-S3 |
|---|---|---|
| **Starlink Direct to Cell** | **decoded:** 1992.5 MHz in the US, 1807.6 MHz in the UK. Users report it from Australia, Japan and Brazil, too ([where, and how sure](#can-i-hear-satellites-where-i-live)) | **decoded:** 1992.5 MHz in the US. One S3 at a window read SIB1 of 437 different cells in three hours, and matched them to satellites while it ran ([how this was checked](docs/EXPERIMENTS.md#two-esp32-s3-boards-at-a-window)). With another program also on [the satellite channels in Australia](docs/REGIONS.md#australia-telstra-and-starlink-26225-and-26275-mhz) ([#20](https://github.com/Keven-Crick/esp32-space-observatory/issues/20)) |
| **LTE towers** | network name, width, level | the same ([#15](https://github.com/Keven-Crick/esp32-space-observatory/pull/15)) |
| **5G towers** | found, with cell ID | the same |
| **Bluetooth LE** | packets, counted by maker | the same |
| **Spectrum, waterfall** | 2.4 GHz, cellular bands, S-band, satellite radio, 5.8 GHz | the same without 5.8 GHz |
| Is a peak real? | control: a sweep with the antenna switched off | no switch, so no control; a second sweep removes most false lines, and satellite radio is [proven by its modulation](docs/RF_TECHNIQUES.md#5-telling-the-sky-from-the-board) |
| Tuning, measured | 1777 to 2929 MHz | 1830 to 2799 MHz |
| Snapshots per second, measured | 42 | 47 on its own USB, 11 on a COM socket with a CH343 bridge |
| GPS module, optional | [on USB](docs/OPTIONAL_HARDWARE.md#gps-module) | on USB, or [on five wires](docs/GPS_MODULE.md): then its pulse measures the crystal, too |
| Band 3, 1805 to 1880 MHz | all of it | from 1830 MHz; towers from 1828.1 MHz, [`SAT_FREQ_MHZ`](docs/REGIONS.md#a-satellite-on-another-frequency) from 1825.5 MHz |
| Sharing on ListenToSpace.com | if you switch it on | the same, without the antenna indicator; [SiriusXM](docs/JOIN_LISTENTOSPACE.md#show-gps-beidou-and-siriusxm-too-optional) needs NumPy |

## Can I hear satellites where I live?
**Only where a mobile carrier offers Starlink Direct to Cell on its own spectrum.** Without one, these satellites are silent over you for now. The same board then still finds LTE and 5G towers, Bluetooth LE, Wi-Fi and, in North America, satellite radio.

The receiver also needs a 5 MHz LTE downlink inside the chip's tuning range: 1777 to 2924 MHz on an ESP32-C6, 1825.5 to 2794.5 MHz on an ESP32-S3. No version looks below that yet. Phone towers at [700 and 850 MHz](#towers-at-700-and-850-mhz) are planned for v1.8.0, with an ESP32-C6.

| Country | Carrier (from public announcements) | Frequency (`SAT_FREQ_MHZ`) | Reported decodes |
|---|---|---|---|
| **United States** | T-Mobile | 1992.5 MHz (default) | **decoded** on XIAO ESP32-C6 ([#5](https://github.com/Keven-Crick/esp32-space-observatory/issues/5), founding receiver) and on [ESP32-S3](docs/EXPERIMENTS.md#two-esp32-s3-boards-at-a-window). [Who hears it right now](https://listentospace.com/#stations) |
| **United Kingdom** | Virgin Media O2 | [1807.6 MHz](docs/REGIONS.md#uk-o2-satellite-18076-mhz-esp32-c6) (C6 only) | **decoded** on XIAO ESP32-C6 ([#8](https://github.com/Keven-Crick/esp32-space-observatory/issues/8), two independent stations) |
| **Australia** | Telstra | [2622.5 and 2627.5 MHz](docs/REGIONS.md#australia-telstra-and-starlink-26225-and-26275-mhz) | **decoded** by one independent user, with the antenna on the board of a XIAO ESP32-C6: 106 satellites with a name in a night of 14 hours, 72 of them `doppler_consistent` ([#39](https://github.com/Keven-Crick/esp32-space-observatory/issues/39), no raw recordings seen). With another program also on an ESP32-S3 ([#20](https://github.com/Keven-Crick/esp32-space-observatory/issues/20)) |
| **Japan** | KDDI au, NTT docomo, SoftBank | [2112.5, 2132.5 and 2167.5 MHz](docs/REGIONS.md#japan-kddi-and-starlink-21125-mhz) | **decoded** by independent users. One station read SIB1 of all three networks within 6 minutes, with an ESP32-C6, the antenna on its board, and the three frequencies in turn ([#42](https://github.com/Keven-Crick/esp32-space-observatory/pull/42)). On KDDI also three public X reports, one of them with a satellite marked `doppler_consistent` (no raw recordings seen) |
| **Brazil** | Vivo | [2687.5 MHz](docs/REGIONS.md#brazil-vivo-and-starlink-26875-mhz) | **decoded (independent picture report):** XIAO ESP32-C6 running v1.6.11 named three satellites `doppler_consistent` on `724-35` (public X picture, no raw recordings seen) |
| **Other countries with a Direct to Cell carrier** | check your carrier's public announcements | depends on the carrier's licensed LTE band | none reported yet; [tell us](https://github.com/Keven-Crick/esp32-space-observatory/issues/new/choose) what you find |

**Not sure about your country?** Search for the names of your carriers together with "Direct to Cell" or "satellite", or ask them. This list has only what carriers and users have published.

## What you need
- **A Seeed XIAO ESP32-C6,** $5 to $6. Everything here was made for this board. Or an [ESP32-S3](#esp32-c6-or-esp32-s3).
- **A flat sticker antenna with a U.FL plug,** about $2 to $4 each. In the US (1992.5 MHz), a 2.4 GHz sticker works well and heard 8 to 16 dB more than the small antenna on the board in an [independent test](https://github.com/Keven-Crick/esp32-space-observatory/issues/5). **In the UK and Europe (1.8 GHz, Band 3), get a wideband LTE U.FL sticker covering 1710 to 1880 MHz (700 to 2700 MHz)** instead of a 2.4 GHz-only sticker.
- **A USB-C cable that carries data,** a window with a view of the sky, and a **Raspberry Pi, Linux computer or Mac.** [Windows](docs/WINDOWS.md) works, too, but live reception there has been tried by one user only. New to terminals? Start with the [First station guide](docs/FIRST_STATION.md).

Prices of 26 December 2026, without shipping and tax. Start without an amplifier; all [other hardware](docs/OPTIONAL_HARDWARE.md) is optional.

## With a board
Run all commands in the folder that `git clone` made [above](#try-it-now-without-hardware). On Linux and Raspberry Pi OS they need a few tools, once: `sudo apt install gcc make python3-venv`.

### 1. Download the file for your chip
The chip is printed on the board. The two files are different.

| Board | File | Tested on real hardware |
|---|---|---|
| **Seeed XIAO ESP32-C6** | [`esp32c6-space-observatory-v1.7.1-rx-only-merged.bin`](https://github.com/Keven-Crick/esp32-space-observatory/releases/latest/download/esp32c6-space-observatory-v1.7.1-rx-only-merged.bin) | this file: all board checks passed, and 42 snapshots per second to our laptop. At a window in the US, the file of v1.7.0 read SIB1 of 7.7 different Starlink cells per minute, and v1.6.23 with its own firmware 3.5 ([how that was measured](docs/RELEASE_NOTES_v1.7.0.md#in-numbers)) |
| **ESP32-S3** | [`esp32s3-space-observatory-v1.7.1-rx-only-merged.bin`](https://github.com/Keven-Crick/esp32-space-observatory/releases/latest/download/esp32s3-space-observatory-v1.7.1-rx-only-merged.bin) | this file: all board checks passed, and 47 snapshots per second, to a PC with an AMD USB controller, and through a USB hub to a laptop. It has been running at a window in the US since 2 January 2027. The file of v1.7.0 read SIB1 of 6.7 different Starlink cells per minute there |

**Put the file into the folder that `git clone` made.** It does not come with `git clone`. Without a browser, the line with `curl` in step 2 downloads it.

**Already flashed? Look at your page first:** under **Station**, *All values*, it says which firmware is on the board, and at *Speed* whether a newer one can send more. 40 or more snapshots per second with a C6, or 45 or more with an S3, is all there is, and you need nothing new. With clearly less it is worth it: files from before v1.7.0 send 28 and 32 at most, and to a PC with an AMD USB controller an S3 sent 15 with v1.7.0 and sends 47 now. Older files go on working. To update the software: [one command](#updating). Checksums: [FIRMWARE-SHA256SUMS.txt](https://github.com/Keven-Crick/esp32-space-observatory/releases/latest/download/FIRMWARE-SHA256SUMS.txt).

### 2. Flash it at `0x0`
This replaces what is on the board. Close serial monitors and browser pages that use it. On an S3 with two sockets take the one marked USB. The one marked UART or COM works too, but is at least four times slower.

**On the command line,** the tested way, in the folder that `git clone` made. The port is the one that appears when you plug in: usually `/dev/ttyACM0` on Linux, `/dev/cu.usbmodem...` on macOS. For an S3, write `esp32s3` instead of `esp32c6` everywhere. **On a Mac, type `brew install python` first** and check that `python3 --version` says 3.11 or newer: Apple's may be older, and `.venv` keeps the Python that made it. Made it with an older one? Delete the folder `.venv` and begin again.
```bash
python3 -m venv .venv
. .venv/bin/activate
python3 -m pip install esptool pyserial
curl -fLO https://github.com/Keven-Crick/esp32-space-observatory/releases/latest/download/esp32c6-space-observatory-v1.7.1-rx-only-merged.bin
python3 -m esptool --chip esp32c6 --port /dev/ttyACM0 write-flash 0x0 esp32c6-space-observatory-v1.7.1-rx-only-merged.bin
```
To keep what is on the board now, save it before the last line: `python3 -m esptool --port /dev/ttyACM0 read-flash 0 ALL backup.bin`.

**Does your station already run as a service?** Then it is using the port. Type `sudo systemctl stop space-observatory` before the last line, and `sudo systemctl start space-observatory` after it. [The same over SSH, without a screen](docs/HEADLESS.md#new-firmware-over-ssh).

**Or in Chrome or Edge:** open [ListenToSpace.com/#get](https://listentospace.com/#get), choose the chip, press *Flash it from this page* and choose the port (`USB JTAG/serial debug unit`). From there it takes about 8 seconds. Is the observatory running? Press *Pause* under **Station** first, and *Resume* afterwards. The page has the same two files, checks file and chip, sets the address by itself, and restarts the board. It has worked on a real ESP32-S3, checked byte for byte; from an ESP32-C6 nobody has [told us](https://github.com/Keven-Crick/esp32-space-observatory/issues/new/choose) yet. On Linux, unplug the board and plug it in again first if `esptool`, or a version of the observatory before v1.7.0, has used it. Step 3 still needs the first three lines above. [Another page, for a downloaded file](firmware/README.md#option-a-ready-made-file-2-minutes-no-esp-idf).

If the board does not answer, hold **BOOT**, tap **RESET**, release **BOOT**, and try again. A write that stops halfway does no harm: the loader is in the ROM of the chip. The [firmware guide](firmware/README.md) has every step in detail, and how to build the image yourself.

### 3. Check it
The board has restarted by itself. Run:
```bash
.venv/bin/python3 scripts/check_board.py /dev/ttyACM0
```
It should name your chip, and its last line should begin with `PASS`. No answer? Unplug the board, plug it in again, and run it once more. No port? Try another cable; many carry only power. An answer, but weak signals on a XIAO C6? The [antenna check](firmware/README.md#5-check-the-board-optional) compares the antenna with the switch released.

### 4. Run the observatory
| | Linux, Raspberry Pi OS | macOS |
|---|---|---|
| Tools, once | done [above](#with-a-board) | `xcode-select --install`, then `brew install gcc python` |
| Decoders, and `pyserial` in `.venv` | `scripts/update.sh` | `CC=gcc-16 NATIVE=-mcpu=native scripts/update.sh` (the number that `brew list gcc` shows) |
| USB permission | if needed: `sudo usermod -aG dialout $USER`, then log out and in again | nothing to do |

```bash
cp .env.example .env
```
Edit `.env` and keep it private:
- `SERIAL_PORT`: the port you found.
- `LAT` and `LON`: where you observe, for the sky view and the satellite names. A nearby town is close enough. While they are zero, no satellite gets a name.
- `ANTENNA`: `1` is the U.FL connector, `0` the ceramic antenna on the board.

```bash
.venv/bin/python3 observatory/server.py
```
Open http://127.0.0.1:8080/. A list on the page goes with you from "Board found" to "First satellite", and says what helps if a step does not work.
- **The first start** measures the error of the board's crystal on an LTE tower. On our S3 at a window, whose crystal is 25 ppm off, that took 25 to 64 seconds with a fast PC. A slower computer needs longer: with one invented tower, on the eighth frequency, a Raspberry Pi 5 took almost 5 minutes with v1.7.0, and something like a Pi 3 almost half an hour. After that, one round takes less than a minute, and the first satellite usually needs a few.
- **No tower within reach?** Then it goes through all frequencies first. That took 6 minutes on a Raspberry Pi 5. On something like a Pi 4 it should take about a quarter of an hour, and on something like a Pi 3 a good half hour. The next start remembers that: it assumes 0 ppm, begins with satellites at once, and searches in between. With `CLOCK_PPM` in `.env` there is no search at all. 1 ppm is about 2 kHz here, and the satellite search covers 10.4 kHz to both sides.
- **Still nothing?** Modern double glazing often has a thin metal coating that weakens radio: try uncoated glass, a window that is slightly open, or an outside wall clear of power lines (a tip from [@thebaldgeek](https://x.com/thebaldgeek/status/2137067932534370609), not measured here).
- **The time of your computer matters, too.** It decides which satellite was overhead. Within two minutes is enough, so any computer with internet time is right.

### Your first evening
| | How |
|---|---|
| **Satellites,** at a window in the US | nothing to do: the observatory listens on 1992.5 MHz by itself. Elsewhere [your region](#outside-the-us-choose-your-region) says what there is |
| **Is this a good place for the antenna?** | on the page, **Aim**: hold the antenna, watch one number, keep the best place ([how it works](docs/OPTIONAL_HARDWARE.md#aim-an-antenna)) |
| **Which networks are around me?** | on the page, *Phone masts*. After an hour or two also [as a table](docs/HEADLESS.md#take-the-results-along-csv-and-json): every tower that it heard |
| **What goes on at 2.4 GHz?** | on the page, under **Station**, *Listen first to: Wi-Fi, Bluetooth, 2400-2484 MHz*: Wi-Fi in the waterfall, Bluetooth packets by maker |
| **Satellite radio,** in North America | a C6 shows it by itself. An S3 proves it by its modulation, and that needs NumPy, once: `.venv/bin/python3 -m pip install numpy`, then start again |

**No Direct to Cell where you live, or no window?** All the rest works anyway. **Only a quick look?** `CLOCK_PPM=0 .venv/bin/python3 observatory/server.py` skips the measurement: spectrum and Bluetooth within minutes, but towers and satellites only if the crystal of your board happens to be right.

### Updating
```bash
scripts/update.sh
```
In the folder of this repository; on macOS with the two settings of step 4 in front. It gets the newest version, builds the decoders and restarts the service. Without a service it shows the line that starts the observatory. If you made the service before v1.7.0, run `scripts/install-service.sh` once more, with the options that you use: then a restart no longer loses the last look at satellites. `.env` and `data/` stay as they are, and nothing is flashed: the [new firmware](#2-flash-it-at-0x0) is faster, but up to you. **From v1.6.2 or older, type `git pull` first,** because the script is new.

**Back to an older version:** `git checkout v1.6.23`, then `scripts/update.sh --no-pull`. To the newest again: `git checkout main`, then `scripts/update.sh`. `.env` and `data/` stay both times. [More about it](docs/FIRST_STATION.md#8-leave-it-running-247-as-a-service-raspberry-pi--linux).

### Run 24/7 as a Linux service (systemd)
```bash
scripts/install-service.sh
```
The observatory then starts with the computer and goes on when you close the terminal. `--host 0.0.0.0` opens the page to your network, `--share-listentospace-public` [shares publicly](#your-page-and-listentospacecom-from-one-board); without them neither happens. `--print` only shows the file that it would write.

After that, `sudo systemctl status space-observatory` tells how it is. `restart`, `stop` and `start` in the place of `status` do what they say, and `journalctl -u space-observatory -f` shows the log. [More about it](docs/HEADLESS.md#keep-it-running).

## Your page and ListenToSpace.com, from one board
If you want, the observatory also publishes a small summary on [ListenToSpace.com](https://listentospace.com/). **That is off until you switch it on:**
```bash
.venv/bin/python3 observatory/server.py --share-listentospace-public
```
It works with an ESP32-C6 and an ESP32-S3. There is no account, and no browser has to stay open. To see first what would become public, without sending anything, take `--preview-listentospace-public` instead. Once you share, your own page also marks the satellites that other stations have read in the same ten minutes.

| | Your own page: stays on your computer | ListenToSpace.com: public, only if you opt in |
|---|---|---|
| **Satellites** | every decode: name, Doppler, delay, frame number, exact time, direction | catalogue numbers of up to 32 named satellites per 10-minute window |
| **Counts** | every scan and detection | rounded, for the same window |
| **Phone towers** | LTE and 5G cells with cell number, area code and network | nothing |
| **Other radio** | Bluetooth packet counts, records of add-on receivers | nothing, or, each only with its own option, the satellites that an optional GPS module hears (GPS, BeiDou and others; not the radio of the ESP32) and carrier energy on SiriusXM satellite frequencies (not decoded). An ESP32-S3 shares only the carriers that it has proven by their modulation |
| **Place** | exact `LAT` and `LON` | nothing, or a map cell of 1° by 2° if you name it with `--share-coarse-grid` |
| **Reception quality** | every level, live | only with a map cell: decodes per scan, signal strength over 4-hour blocks, an antenna indicator, clock calibrated or not |
| **Past days** | what your station recorded, in `data/` | nothing, or daily totals of your map cell on the [reception map](https://listentospace.com/#map) for a year, if you also add `--share-reception-history` |
| **Identity** | the keys of your station | a random label. The server sees your internet address, as every web server does, and does not show it |

A summary is public until 15 minutes after its window and deleted from the server within 20. A record against duplicates, which is not public, stays for 7 days. Daily totals exist only of stations that agreed to them, without names of satellites or times. Summaries of many stations together are separate from this: they name no station and need at least five independent ones ([details](docs/JOIN_LISTENTOSPACE.md)). Wi-Fi names and Bluetooth addresses are never stored, not even on your own computer.

**This is not anonymous.** Which satellites you heard, and when, says something about where you are. Over many passes, or with other receivers nearby, somebody can narrow that down much further than the map cell: [what it can give away](docs/JOIN_LISTENTOSPACE.md#what-it-can-give-away). The left column stays home because it is worse: cell numbers and area codes name your area directly, and Doppler with exact times led back to the receiver within 17 to 130 km in [our own test](docs/POSITIONING.md).

To stop, end the program. To take the last summary and all daily totals back at once, run it with `--withdraw-listentospace-public`. [All about sharing](docs/JOIN_LISTENTOSPACE.md).

**Without sharing** you can still use the site: it predicts passes for any place, and your precise place stays in the browser tab. With `--allow-listentospace` it also shows the live spectrum of your own station, only in your browser. It gets the middle of your area, not the place of your antenna, and cannot give orders. Safari may refuse.

[![Watch the ListenToSpace launch clip: the International Space Station over Earth](docs/media/ListenToSpace-launch-poster.png)](https://raw.githubusercontent.com/Keven-Crick/esp32-space-observatory/main/docs/media/ListenToSpace-launch.mp4)
*The launch clip: 25 seconds, no audio. It shows predicted orbits, partly as a labelled time-lapse.*

## What a bare C6 board really hears
Measured with one XIAO ESP32-C6 and a flat sticker antenna behind a window in the US, without an amplifier. MIB and SIB are the system information that a cell broadcasts to every phone. σ tells how far a message stands above every wrong candidate; 8σ is the threshold.

| Signal | Result | How strong |
|---|---|---|
| **Starlink Direct to Cell**, 1992.5 MHz, 360 km up | **decoded:** MIB, SIB1, SIB2, SIB3 | MIB 10σ to over 100σ, summed over up to 16 s |
| LTE towers, 1.9 to 2.7 GHz | **decoded:** MIB, and SIB1 with the network | strong ones in a few seconds |
| 5G NR towers, 1.9 to 2.7 GHz | **decoded:** MIB of several cells, SIB1 of one | SIB1 from a single 1 ms snapshot in 6 of 18 tries |
| **Satellite radio**, 2.33 GHz, 36,000 km up | **received:** three QPSK carriers proven by their symbol rate. Programmes are encrypted | about +4, 0 and -2 dB signal to noise |
| Bluetooth LE, Wi-Fi, 2.4 GHz | **decoded:** advertising packets; Wi-Fi control frames (that decoder is not included) | strong |
| 5.8 GHz Wi-Fi through the **third harmonic** of the mixer | **decoded:** short control frames of a nearby access point | about 40 dB less sensitive (estimate) |
| S-band telemetry, 2.2 to 2.29 GHz | nothing found | needs a dish |

**Why it works:** Direct to Cell is made for ordinary phones, whose antennas are no better than a sticker. The board holds only 1 ms in every 24 ms or so, so the software adds up many weak looks and aims them at the right millisecond.

GPS, ADS-B, weather satellites and FM are below the tuning range, and Starlink internet at 11 GHz is far above it. [What other hardware would add](docs/OPTIONAL_HARDWARE.md).

### Towers at 700 and 850 MHz
**Planned for v1.8.0, with an ESP32-C6. No version can do it yet.** Directly, a C6 tunes no lower than 1777 MHz. But harmonics in its mixer let it also hear at one third of the frequency of its oscillator, and that opens 713 to 972 MHz, on the board as it is. This way of tuning comes from [esp32-multiband-sdr](https://github.com/kbeckmann/esp32-multiband-sdr) by Konrad Beckmann (GPL-3.0).

What our lab has found so far, with one XIAO ESP32-C6 and a 2.4 GHz sticker antenna at a window in the US, tuned by hand on 31 December 2026:

| Where | What came in |
|---|---|
| **751 MHz,** US Band 13 | **decoded:** one LTE tower, up to SIB1 with its network, the same in 4 of 4 recordings. 5 of 5 controls found nothing, as they should |
| 739 MHz, US Band 12, and 763 MHz | one tower each, too weak to read |
| 873, 882 and 891 MHz, US Band 5 | no tower found |
| With an ESP32-S3 | nothing at 739, 751 and 763 MHz |

**v1.8.0 is to look for strong towers in Bands 12, 13 and 5 by itself.** Later the same range may also be of use for satellites: Verizon wants to use [its 850 MHz band with those of AST SpaceMobile](https://www.militaryaerospace.com/communications/news/55322043/ast-spacemobile-signs-agreement-with-verizon-to-bring-direct-to-cellular-satellite-service-by-2026). We have not tried to receive them.

### How a satellite gets its name
SIB1 carries a cell number, not a catalogue number. On the US network its first part is the number in the name `STARLINK-n`, [verified against orbits](docs/POSITIONING.md) on 4,118 decodes of 512 satellites. Elsewhere that is an assumption, checked so far mostly by two independent [stations in the UK](https://github.com/Keven-Crick/esp32-space-observatory/issues/8), where 58 of 58 and 47 of 47 names fit the sky; and a ground tower can send any number. So every decode is tested at the moment it arrives:

| Shown on the page | What passed | Shared, if you share |
|---|---|---|
| *Broadcast read*, without a name (`decoded_cell_only`) | SIB1 was decoded, but no Direct to Cell satellite has that number, it was below the horizon, its orbital elements are more than 72 hours old, or no `LAT` and `LON` are set | no |
| `STARLINK-n` in amber, *Number fits a satellite* (`pass_time_consistent`) | exactly one satellite has the number, and it was above the horizon at this and every other recent decode of it | no |
| `STARLINK-n` in green, *Moves like a satellite* (`doppler_consistent`) | also, its frequency drifted by at least 25 Hz/s in this pass, more than any fixed tower has shown here (15), **and** the names at this station agree with the sky: at least 3 numbers fit, and misfits are at most 2 or a ninth of those (**Names that fit the sky** under **Station**, *All values*) | yes |

One satellite can send several cells at once, most likely one per beam: in 21,278 detections of our US receiver, 58 % of the looks with a numbered satellite had two or more cells, and in 87 % of these at least two came from the same satellite ([more about it](docs/POSITIONING.md#one-satellite-several-cells)).

The network code is recorded, but never counts as proof. **Limits:** a receiver position that is wrong by less than about 1,000 km, or a clock that is off by less than about 2 minutes, passes these tests. A satellite that is there for only a second or two has a drift that nobody can tell well. So its motion does not count, and its name turns green only with a later look that shows it. In our recordings chance still decided about 12 of 417 cells, and 91 before v1.7.1. What was read is right in any case, because a checksum protects it.

### Other ESP32 chips
| | Tuning, measured | Decoded here | Not yet |
|---|---|---|---|
| ESP32 (LX6) | 1784 to 2910 MHz | Wi-Fi and Bluetooth; energy of LTE | satellites |
| ESP32-C3 | 1850 to 2750 MHz by ESP-SDR's list, not tested here | nothing | everything |

Ready-made firmware exists for the C6 and the [S3](firmware/README.md#esp32-s3); the patch also carries the ESP32. For the others use [ESP-SDR](https://github.com/ESPARGOS/esp-sdr) itself.

## Outside the US: choose your region
```bash
.venv/bin/python3 observatory/server.py --region EU          # or REGION=EU in .env; US is the default
```
| `REGION` | Cellular bands, in MHz | Tunings of the tower search | Also swept |
|---|---|---|---|
| `US` | 1930 to 1990, 2110 to 2180, 2496 to 2690; towers also at 2350 to 2360 | 28 | 2.4 GHz, S-band, satellite radio, 5.8 GHz (C6 only) |
| `EU` (ITU Region 1, also Brazil) | Band 3: 1805 to 1880, Band 1: 2110 to 2170, Band 7: 2620 to 2690 | 17 | 2.4 GHz, S-band |
| `APAC` (ITU Region 3) | Bands 3 and 1, Band 40: 2300 to 2400, Band 41: 2496 to 2690 | 35 | 2.4 GHz |
| `AU` (Australia) | Bands 3, 1 and 7, as in `EU` | 17 | 2.4 GHz, S-band |

**Towers:** the receiver looks at one tuning about every 50 s, half as often while it hears satellites, and every second time it goes back to a tower it knows. LTE towers 10, 15 or 20 MHz wide are decoded up to SIB1, which names the network, narrower ones up to the MIB. LTE without a separate uplink, as in Bands 40 and 41, is not decoded, but 5G there is. Finding SIB1 whatever its length is the work of [@alheir](https://github.com/alheir) ([#15](https://github.com/Keven-Crick/esp32-space-observatory/pull/15)). The first report [from France](docs/REGIONS.md#france-towers-on-three-bands-no-satellite) has towers on all three `EU` bands, and 5G on two of them ([#40](https://github.com/Keven-Crick/esp32-space-observatory/issues/40)).

**Satellites:** `REGION` does not change the satellite frequency. Set `SAT_FREQ_MHZ` to the downlink of your carrier from [the table above](#can-i-hear-satellites-where-i-live), or `SAT_FREQS_MHZ` to several of them in turn. SIB1 is also read in other formats than the one over the US, again thanks to [@alheir](https://github.com/alheir) ([#19](https://github.com/Keven-Crick/esp32-space-observatory/pull/19)); no satellite that needs this has been heard yet. Wherever you are, a name that does not pass every check is held back and never shared. [Band 3, the UK, France, Australia, Japan, Brazil, and what counts as proof](docs/REGIONS.md).

## More ways to use it
| | |
|---|---|
| **Day and night, without a screen** | open the page from any computer in your network, or over SSH, and let `systemd` keep it running: [docs/HEADLESS.md](docs/HEADLESS.md) |
| **As a table** | towers and satellite passes as CSV or JSON, for a spreadsheet or your own program: [four addresses and a script](docs/HEADLESS.md#take-the-results-along-csv-and-json) |
| **Aim an antenna** | hold it, watch one number, keep the best place: SiriusXM, the satellite frequency, phone masts, or the satellites of a GPS module: [how it works](docs/OPTIONAL_HARDWARE.md#aim-an-antenna) |
| **Did the change help?** | two antennas, windows, reflectors or boards compared fairly, with how sure the result is. As CSV, JSON or Markdown, without your coordinates: [docs/EXPERIMENTS.md](docs/EXPERIMENTS.md) |
| **With a GPS module** | which GPS, Galileo, GLONASS, BeiDou and QZSS satellites it hears, next to Starlink. On an ESP32-S3 its pulse also measures the crystal: [on USB](docs/OPTIONAL_HARDWARE.md#gps-module), [on the board](docs/GPS_MODULE.md) |
| **With SDR++** | an ESP32-S3 receives without a break, and you listen to a window of 250 kHz between 2204 and 2804 MHz. Not for the satellites: [docs/SDR_PROGRAMS.md](docs/SDR_PROGRAMS.md) |
| **On the road** | a log of the LTE and 5G towers along your way, with a GPS receiver, kept on your computer only (idea from `@Maticated`): [docs/DRIVE_TEST.md](docs/DRIVE_TEST.md) |
| **To show around** | *Picture to share* on the page, under **Station**: counts, the day and the kinds of signal. A screenshot of the page can show where you live, this picture does not |
| **On your wall** | `/kiosk` for an old tablet, `/api/frame.png` and `/api/frame.bmp` for an e-ink frame, Home Assistant or a $14 ESP32 display: [docs/PHOTO_FRAME.md](docs/PHOTO_FRAME.md) |
| **On your TV** | `/tv` for a 10-foot living-room screen, `/api/stream.mjpeg` and `/api/frame.jpg` for VLC, Kodi, AirPlay, Chromecast or Home Assistant: [docs/TV_STREAMING.md](docs/TV_STREAMING.md) |
| **With a Flipper Zero** | signals below 1 GHz on the same page, receive only: [addons/flipper](addons/flipper/README.md) |
| **With a reflector** | a steel mesh 45 mm behind the sticker raised satellite radio by 1.7 to 2.8 dB: [measurements](docs/window-reflector.md), [parts to print](hardware/reflector/README.md) |
| **On Windows** | in PowerShell, contributed by `@Qpsk1234`. Building and the demo were checked on a clean Windows 11, live reception by `@Qpsk1234` only: [docs/WINDOWS.md](docs/WINDOWS.md) |
| **With an M5Stack Unit C6L** | an ESP32-C6 whose antenna cannot be switched needs a build of its own (`NO_RF_SWITCH=1`, contributed by `@Qpsk1234`): [docs/UNIT_C6L.md](docs/UNIT_C6L.md) |
| **As a group** | your own small server puts several stations on one map, apart from ListenToSpace.com: [collector](collector/README.md) |
| **Your own satellites** | add up to 100 local predicted satellites from `data/tle/local.csv` without extra CelesTrak traffic: [how to fetch it](#your-own-satellites-in-the-sky) |

## What is in this repository
| Folder | | State |
|---|---|---|
| [`firmware/`](firmware/README.md) | the extension of ESP-SDR for C6 and S3: snapshots on exact cycles, on-chip panorama, transmit audit | [ready to flash](https://github.com/Keven-Crick/esp32-space-observatory/releases/latest); both images ran on real boards |
| [`decoders/`](decoders/README.md) | LTE, 5G NR, Bluetooth LE and satellite radio in C11 and Python; an integer-only receiver that fits on the chip | used on real signals; the on-chip one only offline |
| [`observatory/`](observatory/) | live receiver, page with 3D sky, frames and kiosk, demo | works |
| [`positioning/`](docs/POSITIONING.md) | finds the receiver on the globe from Doppler and area codes, without GPS | experimental: 17 to 130 km on one real archive |
| [`lib/`](lib/README.md) | two C files for your own firmware: a decoded LTE or 5G message becomes operator, area code and cell number. | tested with synthetic messages, not yet on a real chip |
| [`addons/flipper/`](addons/flipper/README.md) | a Flipper Zero as a receive-only ear below 1 GHz | tested on a synthetic Flipper, not yet on a real one |
| [`collector/`](collector/README.md) | many stations on one map, off by default | works, tested locally |
| [`sdio-sdr/`](sdio-sdr/README.md) | 2 MS/s without gaps into a Raspberry Pi 5, with Linux driver | experimental: simulated, never run on wires |
| [`hardware/reflector/`](hardware/reflector/README.md) | printable frame for the mesh reflector | v1 printed and measured; v2, the files here, not printed yet |
| [`docs/`](docs/) | the guides linked on this page, and two for developers: [how the receiver is driven](docs/RF_TECHNIQUES.md), [decoder reference](docs/DECODERS.md) | |
| [`scripts/`](scripts/), [`tests/`](tests/), [`samples/`](samples/README.md) | update and service, board and antenna checks, export, the test run, synthetic recordings | works |

## Your location is in your data
**Do not publish your `data/` folder.** A receiver log says where it was recorded, which is why every recording in this repository is synthetic. In live mode the program uses the network for three things, and only the first is on by default:
- **Orbital elements** come from CelesTrak, which limits how often one address may ask. After an HTTP 403 the observatory waits 2 hours and goes on receiving.
- **ListenToSpace.com:** [what is sent, and what stays](#your-page-and-listentospacecom-from-one-board).
- **A collector** that you name in `.env`: [what is sent](collector/README.md#what-a-station-sends-every-10-minutes).

How to keep a station private, and how to report a security problem: [SECURITY.md](SECURITY.md).

### Your own satellites in the sky
To show extra predicted satellites on your own page (under **Now**, *Everything overhead*), put a CelesTrak GP CSV file (`FORMAT=csv`) at `DATA_DIR/tle/local.csv` (by default `data/tle/local.csv`). The observatory never fetches or refreshes this file; it reads at most 100 rows once an hour, supports six-digit catalogue numbers, skips numbers and names already in the built-in catalogue, leaves out orbits older than 30 days (counted in the terminal), sets no frequency or Doppler, and never shows these satellites to guests (`/kiosk`, `/tv`, `/api/frame.png`, `ALLOW_WEB_ORIGIN`) or in ListenToSpace sharing.

To fetch one or a few satellites by hand (for example CBERS-4A, catalogue number `44883`):
```bash
mkdir -p data/tle
curl --compressed --fail -sS "https://celestrak.org/NORAD/elements/gp.php?CATNR=44883&FORMAT=csv" -o data/tle/local.csv
```
To combine several queries into one file, keep the header line from the first response and append only the data rows from the next ones. If you automate this with a script, follow [CelesTrak's usage policy](https://celestrak.org/usage-policy.php): ask for compressed data, do not refresh more often than needed, and stop immediately at the first HTTP answer that is not 200 (including 404).

## Check it, change it
```bash
python3 -m venv .venv && . .venv/bin/activate && pip install -r requirements.txt
scripts/test_repo.sh        # decoders, controls, live path, network client, privacy; no hardware. 11 minutes on a Raspberry Pi 5
```
Needs Linux, `gcc` and `make`. Tested on Linux, x86-64 and ARM; the macOS build, the demo and reception with an ESP32-C6 (with a firmware built before v1.7.0) were run on an Apple M4 Pro.

Contributions are welcome, above all reports from other places, boards and antennas: [CONTRIBUTING.md](CONTRIBUTING.md). What changed in each version: [CHANGELOG.md](CHANGELOG.md).

## Projects that use something from here
**Building something?** Start with the [decoder reference](docs/DECODERS.md) (commands, JSON, recording format, C library) and [how the receiver is driven](docs/RF_TECHNIQUES.md) (exact timing, retuning, crystal). [Tell us](https://github.com/Keven-Crick/esp32-space-observatory/issues/new/choose), and it can be listed here. These are independent projects; questions about them go to their authors.
- **[esp-sideband](https://github.com/vincentkoc/esp-sideband)** by Vincent Koc: offline, receive-only replay of terrestrial 5G NR and LTE TDD broadcasts captured with an Observatory C6 ([PR #2](https://github.com/vincentkoc/esp-sideband/pull/2), merged 29 December 2026).
- **[Magnetosphere](https://github.com/Svyable/magnetosphere)** ([live](https://svyable.github.io/magnetosphere/)): space weather around the Earth, in the browser. Checks a frequency against the [tuning ranges measured here](#esp32-c6-or-esp32-s3) and links to the public stations on ListenToSpace.
- **[ESP32 Tower Compare](https://github.com/justinmclean/esp32-tower-compare)** by Justin Mclean, GPL-3.0: a handheld on an M5Stack CoreS3 that compares the 4G and 5G towers of Telstra, Optus and Vodafone in Australia. Its network reader borrows from the LTE reader of this project. It has also read SIB1 on Telstra's two satellite channels, in Hobart and in Sydney ([#20](https://github.com/Keven-Crick/esp32-space-observatory/issues/20)).
- **[esp32-sdr-rs](https://github.com/offlabelsilicon/esp32-sdr-rs)** by offlabelsilicon, GPL-3.0: a software radio framework in bare-metal Rust for the ESP32-S3 and the classic ESP32. It credits two ideas: starting a capture on an exact CPU cycle, and fast retuning with cached registers. It can be built with transmit code; that is theirs, and none of it is here.

## Credits and licence
Copyright (C) 2026 Keven Crick and contributors. **GPL-3.0**, except the Linux module (GPL-2.0) and third-party parts: [NOTICE.md](NOTICE.md).

- **Florian Euchner / ESPARGOS and contributors**, [ESP-SDR](https://github.com/ESPARGOS/esp-sdr): the raw I/Q path, the receive-only firmware, the tuning below 2.21 GHz. See also F. Euchner et al., [ESPARGOS](https://arxiv.org/abs/2502.09405).
- **Konrad Beckmann**, [esp32-multiband-sdr](https://github.com/kbeckmann/esp32-multiband-sdr) (GPL-3.0): the way to reach 713 to 972 MHz on an ESP32-C6, [planned for v1.8.0](#towers-at-700-and-850-mhz). None of its code is in here so far.
- Reception on a harmonic of the mixer is a known effect: J. A. Weldon et al., [doi:10.1109/4.972151](https://doi.org/10.1109/4.972151); Z. An, Q. Lin, L. Yang, [doi:10.1145/3241539.3241569](https://doi.org/10.1145/3241539.3241569).
- Positioning with Starlink signals: J. Khalife, M. Neinavaie, Z. Kassas, [doi:10.1109/TAES.2021.3113880](https://doi.org/10.1109/TAES.2021.3113880).
- three.js, the typeface Inter, NVIDIA Sionna (tables), Natural Earth, Yale Bright Star Catalogue, CelesTrak, NASA imagery in the launch clip.

Thanks to [LC-Linkous](https://github.com/LC-Linkous) (firmware guide, board and antenna checks, issue forms, first independent test, network fixes), [uselessbusinessclown](https://github.com/uselessbusinessclown) (code review and fixes), [alheir](https://github.com/alheir) (LTE towers on the ESP32-S3, SIB1 of 10 MHz towers and of other satellite formats, the full US tower search and [tracking down duplicate towers in Argentina](https://github.com/Keven-Crick/esp32-space-observatory/issues/21)), [thebaldgeek](https://github.com/thebaldgeek) (first field report, sharing from a headless computer, the push for one-line updates and a proper service), [denisovan222](https://github.com/denisovan222) (first UK satellite decode), [markjamesware](https://github.com/markjamesware) (second UK station, and how it came to hear satellites next to strong phone masts), [justinmclean](https://github.com/justinmclean) (first report from the satellite channels in Australia, from two cities), [gwgr](https://github.com/gwgr) (first report from Australia with this program, and 106 satellites in one night with the antenna on the board), [qpsk1234](https://github.com/qpsk1234) (`@Qpsk1234`: M5Stack Unit C6L GPIO3 safety catch and no-switch build, Windows PowerShell + MinGW-w64 host support, and `SAT_FREQS_MHZ` multi-band rotation for Japan D2C), [Shigerx](https://github.com/Shigerx) of FlexGear (first build and reception on a Mac, all three satellite networks of Japan, and recordings with a gap in which every LTE tower was lost), [asleugim](https://github.com/asleugim) (crystals that are far off, satellites farther off their frequency, a page that remembers after a restart, a second look at weak satellites), [wixyvir](https://github.com/wixyvir) (first report from France), [muhammadrauf786](https://github.com/muhammadrauf786) (records that survive a damaged file, a full disk and a power cut) and [RueClaw](https://github.com/RueClaw/public-data/blob/main/reviews/esp32-space-observatory.md) (independent review).

/* app.js: the page of the observatory. Copyright (C) 2026 Keven Crick. SPDX-License-Identifier: GPL-3.0-only
   It answers three questions: what am I hearing right now, what is new since yesterday (new.js), and how can I receive better (new.js, aim.js). card.js draws a picture to show around.
   It reads /api/state, /api/sky, /api/history and /api/stations of its own server. How sure something is, and in which words, comes from there (evidence.py), so that every page says the same.
   All text is set as text, never as HTML. */
(() => {
'use strict';
const $ = s => document.querySelector(s), D = Math.PI / 180, RE = 6371, HOUR = 36e5, SIDES = ['N', 'NE', 'E', 'SE', 'S', 'SW', 'W', 'NW'];
const has = v => v !== null && v !== undefined, minus = t => t.replace('-', '\u2212'), num = (v, d = 1) => has(v) ? minus((+v).toFixed(d)) : '\u2013', whole = v => Math.round(v).toLocaleString('en-US'), side = a => SIDES[Math.round(a / 45) % 8], plural = (n, one, many = `${one}s`) => `${whole(n)} ${n === 1 ? one : many}`;
let S = null, K = null, N = [], skew = 0, contact = 0, lost = false, uiRev = null;
const now = () => Date.now() + skew, since = t => (now() - (typeof t === 'number' ? t * 1000 : Date.parse(t))) / 1000, recent = r => since(r.ts_utc) < 3600;
const span = s => s < 90 ? `${Math.max(0, s).toFixed(0)} s` : s < 5400 ? `${(s / 60).toFixed(0)} min` : s < 172800 ? `${(s / 3600).toFixed(0)} h` : `${(s / 86400).toFixed(0)} days`, ago = t => span(since(t)), utc = t => new Date(t).toISOString().slice(11, 19);

/* a new element. What is not an element becomes text in it */
function el(tag, cls, ...kids) { const e = document.createElement(tag); if (cls) e.className = cls; e.append(...kids.filter(k => has(k) && k !== '')); return e; }
const put = (e, t) => { if (e.textContent !== t) e.textContent = t; }, press = (box, v) => { for (const b of box.children) b.setAttribute('aria-pressed', b.dataset.v === v); };
/* a list whose rows stay the same elements as long as their keys do: the focus, a selection and a finger on a row survive the next answer of the server */
function rows(box, list, key, make, fill, empty) {
  const had = box.kept || new Map(), kept = new Map(), at = document.activeElement;
  for (const q of list) { const k = key(q), r = had.get(k) || make(q); r.of = q; fill(r, q); kept.set(k, r); }
  const want = kept.size ? [...kept.values()] : [el('li', 'idle', empty)];
  if (want.length !== box.children.length || !kept.size || want.some((r, i) => box.children[i] !== r)) { box.replaceChildren(...want); if (at !== document.activeElement && box.contains(at)) at.focus({ preventScroll: true }); }
  box.kept = kept;
}
async function get(path) { const r = await fetch(path, { cache: 'no-store', signal: AbortSignal.timeout?.(10000) }); if (!r.ok) throw new Error(r.status); return r.json(); }
async function post(path, body) {
  try { const r = await fetch(path, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) }), a = await r.json().catch(() => ({})); return r.ok ? { ...a, error: null } : { error: a.error || `The observatory answers ${r.status}` }; } catch { return { error: 'The observatory does not answer' }; }
}

/* ---- how sure: five dots and the word for the step. A GPS module is another receiver, so what it hears has no step ---- */
const rungs = n => { const e = el('span', 'rungs'); for (let i = 1; i < 6; i++) e.append(el('i', i <= n ? 'on' : '')); return e; }, tier = c => c.heard?.tier || 'none', word = n => S.ladder[n - 1][0];
function how(e, step, says) { const t = `${step} ${says}`; if (e.said !== t) { e.said = t; e.replaceChildren(...(step > 1 ? [rungs(step)] : []), says); } }

/* ---- the line at the top ---- */
const STATE = { receiving: ['Live', 'decoded'], idle: ['Live', 'decoded'], calibrating: ['Setting its clock', 'carrier'], paused: ['Paused', 'carrier'], cooling: ['Too warm', 'carrier'], 'no board': ['No board', 'bad'], error: ['Error', 'bad'], stopped: ['Stopped', 'bad'] };
/* what the receiver does now, in words for people. Its own words are made for its log */
function doing(H) {
  const w = H.what || '', mhz = w.match(/[\d.]+(?= MHz)/)?.[0];
  if (S.aim) return `at ${S.aim}`; if (H.state === 'idle') return 'a short break'; if (H.state !== 'receiving' && H.state !== 'calibrating') return '';
  return /^crystal/.test(w) ? 'checking its clock on a phone mast' : /^SiriusXM/.test(w) ? 'listening for SiriusXM' : /satellites$/.test(w) ? `listening for satellites on ${mhz} MHz` : /cells near/.test(w) ? `looking for phone masts near ${mhz} MHz` : /^Bluetooth/.test(w) ? 'listening to Bluetooth devices' : /^\d+-\d+ MHz/.test(w) ? `sweeping ${w.replace('-', ' to ')}` : w;
}
function header() {
  const H = S.health || {}, silent = ['receiving', 'idle'].includes(H.state) && since(H.ts_utc) > 300, waits = S.paused && S.mode !== 'demo' && H.state !== 'paused' && STATE[H.state]?.[1] !== 'bad';
  const [mode, tone] = lost ? ['No answer', 'bad'] : waits ? ['Pausing', 'carrier'] : S.paused && S.mode === 'demo' ? STATE.paused : S.aim ? ['Aiming', 'decoded'] : silent ? [`No news for ${ago(H.ts_utc)}`, 'carrier'] : STATE[H.state] || ['Starting', 'carrier'];
  put($('#mode'), mode); $('#lamp').className = `${tone}${tone === 'decoded' ? ' on' : ''}`; put($('#doing'), lost ? '' : doing(H)); $('#demo').hidden = S.mode !== 'demo'; document.body.classList.toggle('lost', lost);
  const m = S.member_sharing || {}, open = /^preview/.test(m.state) ? 'Preview' : m.sharing || m.visibility === 'public' ? 'Public' : 'Private'; put($('#public'), open); $('#public').className = open === 'Public' ? 'live' : '';
}

/* ---- the last thing that was read, or what is wrong ---- */
/* the best decode of the last look that read a broadcast at all */
function lastRead() {
  const L = S.sat_detection.filter(r => r.step > 2), z = L.at(-1); if (!z) return null;
  return L.filter(r => r.dwell === z.dwell && Math.abs(Date.parse(r.ts_utc) - Date.parse(z.ts_utc)) < 6e4).reduce((a, b) => b.step > a.step || b.step === a.step && b.mib_sigma > a.mib_sigma ? b : a);
}
/* no phone mast could be read, and nothing else has told the error of the crystal: the receiver takes it for zero. Many boards hear no satellite that way */
const assumed = H => has(H.clock_ppm) && H.cal_source === 'uncalibrated', ASSUMED = 'No phone mast could be read, so it takes its crystal for exact. If that is wrong, no satellite comes. It goes on looking for a mast in between: a window helps, or CLOCK_PPM in the file .env if you know the error.';
/* why the receiver does not work, by the words of its log: each reason has another remedy. "no board": the port is missing or cannot be opened, or nobody answers. "error": the board is fine and something else is wrong, or, with a text in H.error, this program has a fault */
const late = H => H.state === 'error' && /^Command /.test(H.what);
function away(H) {
  const w = H.what || '', again = 'It tries again every 15 seconds.';
  if (H.error) return ['The receiver had an error', `${again} The terminal has the details: please report them.`];
  if (late(H)) return ['This computer is too slow', `Decoding one recording took longer than three minutes. The board is fine. Close other programs, or take a faster computer. ${again}`];
  if (H.state === 'error' || /^pyserial/.test(w)) return ['Something keeps the receiver from working', `${w.replace(/^\[Errno \d+\] /, '')}. ${/^pyserial/.test(w) ? '' : /^SAT_/.test(w) ? 'Change that in the file .env, then start again.' : again}`.trim()];
  if (/no answer on/.test(w)) return ['The board does not answer', 'The port opens, but nobody answers. Flash the firmware of this project, or press the reset button.'];
  if (/^\[Errno 13\]/.test(w)) return ['You may not use the port yet', `The board is there, but your user may not open ${H.port}. On Linux type: sudo usermod -aG dialout $USER. Then log out, log in and start the observatory again.`];
  if (/lock port|^\[Errno 16\]|Access is denied/.test(w)) return ['Another program has the board', `Only one program at a time can use ${H.port}. Close the other one, for example a serial monitor or a second observatory. ${again}`];
  return ['The board does not answer', `Is it plugged in, and is its port ${H.port}? The cable may carry only power. ${again}`];
}
function trouble() {
  const H = S.health || {}, warm = has(H.max_die_c) ? H.max_die_c : H.chip === 'esp32s3' ? 68 : 65;
  if (lost) return ['bad', 'The observatory does not answer', `Last contact at ${utc(contact)} UTC. Is the program still running? This page goes on by itself as soon as it answers.`];
  if (H.state === 'stopped') return ['bad', 'Stopped for safety', `The check of the transmit counters failed: ${H.what}`];
  if (H.state === 'no board' || H.state === 'error') return ['bad', ...away(H)];
  if (H.state === 'cooling') return ['carrier', 'Too warm, so it rests', `The chip has ${num(H.die_temp_c)} \u00B0C and listens again below ${num(warm, 0)} \u00B0C. Give the board some air or shade.`];
  if (H.state === 'paused' || S.paused) return ['carrier', S.mode === 'demo' || H.state === 'paused' ? 'Paused' : 'Pausing', S.mode === 'demo' ? 'The demo has no board, so its signals go on.' : H.state === 'paused' ? 'The serial port is free for other programs.' : 'It finishes the current step, then the serial port is free.', ['Resume', () => pause(false)]];
  if (S.aim) return ['carrier', 'Somebody is aiming the antenna', 'The station does nothing else meanwhile, so it finds no new satellites.', ['Go there', () => { location.hash = '#aim'; }]];
  if (H.state === 'calibrating') return ['carrier', 'Setting its clock', 'The board listens to a phone mast to correct its crystal. The first time that takes about a minute if a phone mast is strong. If none can be read, it takes about 6 minutes on a Raspberry Pi 5, and over half an hour on a much slower computer. No satellite appears before.'];
  if (!S.site.set) return ['carrier', 'Your place is missing', 'Write LAT and LON into the file .env, then start again. Until then this is the sky of a place in the Atlantic, and no satellite gets its name. Both stay on this computer.'];
  return null;
}
/* the next satellite that comes up high, from the tracks that are drawn anyway */
function nextHigh() {
  const t = now() / 1000 - K.epoch; let best = null;
  for (const c of K.up) if (c.g === 'd2c') { const p = c.trk.reduce((a, b) => b[2] > a[2] ? b : a); if (p[2] > 38 && p[0] - t > 40 && (!best || p[0] < best[0])) best = [p[0], c.name, p[0] - t]; }
  return best ? `Next high pass: ${best[1]} in about ${Math.max(1, Math.round(best[2] / 60))} min` : '';
}
let shown = '';
function hero() {
  const box = $('#hero'), bad = trouble(), r = lastRead(), act = $('#h-act'), c = r?.match?.name && K?.up.find(q => q.name === r.match.name), fresh = r && since(r.ts_utc) < 600;
  box.className = `hero ${bad ? bad[0] : r ? r.step > 4 ? 'decoded' : 'carrier' : ''}${bad?.[0] === 'bad' ? ' bad' : ''}`;
  put($('#h-when'), bad ? '' : r ? `${since(r.ts_utc) < 120 ? 'Just read' : 'Last read'} \u00B7 ${ago(r.ts_utc)} ago` : ''); $('#h-when').hidden = bad || !r; put($('#h-name'), bad ? bad[1] : r ? r.match?.name || 'A satellite broadcast' : 'Nothing read yet');
  $('#h-how').hidden = !!bad || !r; if (r) how($('#h-how'), r.step, word(r.step));
  put($('#h-more'), bad ? bad[2] : !r ? 'It is searching. A pass takes 3 to 4 minutes, and not every satellite sends to where you are.' : [S.ladder[r.step - 1][1], !r.match?.name && 'Which one it was, is not known.'].filter(Boolean).join(' '));
  act.hidden = !(bad?.[3] || !bad && r); if (!act.hidden) { put(act, bad ? bad[3][0] : 'How do we know?'); act.onclick = bad ? bad[3][1] : () => craft(c, r); }
  const key = r && !bad ? r.ts_utc : ''; if (key && shown && key !== shown && fresh) { box.classList.remove('fresh'); void box.offsetWidth; box.classList.add('fresh'); if (c) dome?.flash(c.name); } if (key) shown = key;
}

/* ---- the sky ---- */
let dome = null, all = false, unfolded = false; const OTHER = ['gps', 'glo', 'gal', 'bds', 'qzs', 'iss', 'wx', 'com', 'local'], radio = () => S.choices.includes('2320-2345'), mine = c => c.g === 'd2c' || c.g === 'sxm' && radio() || !!c.heard;
/* where it is at this moment, between two points of its track: the server looks only every 15 seconds */
function where(c) {
  const t = now() / 1000 - K.epoch, T = c.trk, i = T.findIndex(p => p[0] > t); if (i < 1) return c;
  const [a, b] = [T[i - 1], T[i]], f = (t - a[0]) / (b[0] - a[0]), up = a[2] + (b[2] - a[2]) * f, s = RE * Math.sin(up * D); return { el: up, az: (a[1] + (((b[1] - a[1] + 540) % 360) - 180) * f + 360) % 360, km: Math.sqrt(s * s + 2 * RE * c.alt + c.alt * c.alt) - s };
}
function sky() {
  if (!K || !S) return; const box = $('#sky3d');
  if (!dome && box.clientWidth) {
    if (window.Sky3D?.supported()) dome = window.Sky3D.create(box, { mode: 'dome', site: { lat: S.site.lat, lon: S.site.lon }, onSelect: c => c && craft(K.up.find(q => q.name === c.name)) });
    else { $('#sky-mode').hidden = true; box.replaceChildren(el('p', '', 'No graphics chip is available to this browser, so the 3D sky is not drawn. The list has the same satellites, and the ', Object.assign(el('a', '', 'TV page'), { href: '/tv?view=sky' }), ' draws them in two dimensions.')); dome = { update() {}, setMode() {}, zoomPreset() {}, setStations() {}, lock() {}, setFocus() {}, reserve() {}, flash() {} }; }
    dome.setStations(N);
  }
  dome?.update({ up: K.up, epochMs: K.epoch * 1000, nowMs: now(), catalogue: K.craft, skyOff: all ? [] : [...OTHER, ...(radio() ? [] : ['sxm'])] }); $('#legend .module').hidden = !K.gnss; hero(); list(); reserve();
}
/* names of satellites stay clear of what is written over the sky */
function reserve() { const o = $('#sky3d').getBoundingClientRect(); dome?.reserve(['#hero', '#legend', '#sky-mode', '#sky-zoom'].map(q => $(q).getBoundingClientRect()).filter(r => r.width && r.bottom > o.top && r.top < o.bottom).map(r => ({ x: r.left - o.left, y: r.top - o.top, w: r.width + 10, h: r.height + 6 }))); }
/* three groups, so that nobody takes a prediction for something that was heard, or the GPS module for the ESP32. A satellite that has set is not in the list any more. A signal that names no satellite has a row, too, for four minutes: a pass takes 3 to 4 */
const GROUPS = { esp: 'Heard by the ESP32, still in your sky', module: 'Heard by the GPS module', none: 'Overhead, only predicted' }, group = q => q.r ? 'esp' : q.m || q.c.heard?.tier === 'module' ? 'module' : q.c.heard ? 'esp' : 'none', unnamed = r => r.step > 2 ? 'A broadcast without a name' : 'A signal without a number';
/* what the GPS module hears of systems whose orbits are not here, because this computer is offline or CelesTrak makes it wait: nobody can tell where these satellites stand, but their numbers are known. A single one that is missing in the list stands below 5 degrees */
const SYSTEMS = { gps: 'GPS', bds: 'BeiDou', gal: 'Galileo', glo: 'GLONASS', qzs: 'QZSS' }, placeless = () => { const H = K.gnss?.heard || {}; return Object.keys(SYSTEMS).filter(s => H[s]?.length && !K.groups.some(g => g.id === s)).map(s => `${SYSTEMS[s]} ${H[s].join(', ')}`).join(', '); };
function list() {
  if (!K || !S) return; const L = K.up.map(c => ({ c, at: where(c) })).filter(q => q.at.el > 0 && (all || mine(q.c))), blank = S.sat_detection.filter(r => r.step < 4 && since(r.ts_utc) < 240).at(-1), few = matchMedia('(max-width: 640px)').matches && L.length > 9, more = $('#up-more');
  const G = [], m = placeless(); if (blank) L.splice(L.findLastIndex(q => group(q) === 'esp') + 1, 0, { r: blank }); if (m) L.splice(L.findLastIndex(q => group(q) !== 'none') + 1, 0, { m }); for (const q of few && !unfolded ? L.slice(0, 8) : L) { const g = group(q); if (G.at(-1)?.g !== g) G.push({ g, head: true }); G.push({ ...q, g }); } if (!K.groups.length) G.push({ head: true, g: 'orbits' });
  rows($('#up'), G, q => q.head ? `group ${q.g}` : q.r ? 'blank' : q.m ? 'placeless' : q.c.name, q => {
    if (q.head) return q.g === 'orbits' ? el('li', 'idle', 'The orbits of the satellites are not here yet. They come from the internet, once a day.') : el('li', 'group', GROUPS[q.g]); const b = el('button', '', el('i', 'dot'), el('b'), el('span', 'where'), el('span', 'km'), el('span', 'how')), li = el('li', '', b), c = () => li.of.c; b.type = 'button';
    b.onclick = () => { if (li.of.m) return placelessSheet(li.of.m); if (c()) dome?.lock(c().name); craft(c(), li.of.r); }; b.onpointerenter = () => c() && dome?.setFocus(c().name); b.onpointerleave = () => dome?.setFocus(null); return li;
  }, (li, { c, at, r, m, g, head }) => {
    if (head) return; const b = li.firstChild, [, name, there, far, sure] = b.children; if (m) { b.className = 'module placeless'; put(name, m); there.hidden = far.hidden = true; how(sure, 1, 'Their places are missing until their orbits have come'); return; }
    const kind = r ? 'carrier blank' : tier(c), step = r ? r.step : c.heard?.step; if (b.className !== kind) b.className = kind; put(name, r ? unnamed(r) : c.nav ? c.short : c.name);
    there.hidden = !!r; put(there, r ? '' : `${side(at.az)} ${num(at.el, 0)}\u00B0`); put(far, r ? `${ago(r.ts_utc)} ago` : `${whole(at.km)} km`); sure.hidden = g !== 'esp'; if (g === 'esp') how(sure, step, word(step));
  }, 'None of them is up right now.');
  put($('#next'), nextHigh()); more.hidden = !few; if (few) put(more, unfolded ? 'Show fewer' : `Show all ${L.length}`);
}
function figures() {
  const read = S.sat_detection.filter(r => r.step > 3 && recent(r)), names = new Set(read.map(r => r.match.name)).size, sure = new Set(read.filter(r => r.step > 4).map(r => r.match.name)).size, x = S.bands['2320-2345'], n = x?.control && recent(x) ? x.carriers.filter(q => q.excess_db >= .6).length : new Set((S.sdars || []).filter(recent).flatMap(r => r.carriers.filter(q => q.found).map(q => q.mhz))).size;
  const F = [[names, `satellite${names === 1 ? '' : 's'}${!names ? '' : sure === names ? ', proven' : sure ? `, ${sure} proven` : ', not proven'}`], ...(radio() ? [[n, `SiriusXM signal${n === 1 ? '' : 's'}`]] : []), [new Set(S.cell.filter(recent).map(c => `${c.tech} ${c.fc_mhz} ${c.pci}`)).size, 'phone mast signals'], [new Set(S.ble.filter(recent).flatMap(r => r.companies.map(q => q[0]))).size, 'Bluetooth makers']];
  const t = JSON.stringify(F), box = $('#figs'); if (box.said === t) return; box.said = t; const g = el('div', '', ...F.map(([v, k]) => el('p', '', el('b', '', whole(v)), el('span', '', k)))); g.style.gridTemplateColumns = `repeat(${F.length}, minmax(0, 1fr))`; box.replaceChildren(el('p', '', 'In the last hour'), g);
}

/* ---- the first start: what has to happen before the first satellite, until it is there ---- */
const CHIP = { esp32c6: 'ESP32-C6', esp32s3: 'ESP32-S3' }, chip = H => CHIP[H.chip] || H.chip || 'The board', MOST = { esp32c6: 42, esp32s3: 47 }, own = H => H.socket === 'USB' && MOST[H.chip], slow = H => has(H.looks_per_s) && H.looks_per_s < (own(H) / 2 || 8), faster = H => !own(H) ? 'The socket marked USB is faster' : newest(H) ? `The board can send up to ${own(H)}, so this computer sets the limit, or a USB hub that it shares` : `With the firmware of v1.7.1 it can be up to ${own(H)}`;      /* MOST: snapshots per second that the chip's own USB can send */
/* every published firmware says when it was built, so that time is its name. From NEWEST on a USB packet has 63 bytes, and no other file sends more */
const NEWEST = '2027-01-01T05:42:10Z', BUILT = { '2026-12-26T21:26:14Z': 'from before v1.7.0', '2026-12-26T22:00:10Z': 'from before v1.7.0', '2026-12-31T12:08:45Z': 'v1.7.0', '2026-12-31T13:55:21Z': 'v1.7.0', '2027-01-01T05:42:10Z': 'v1.7.1', '2027-01-01T12:21:08Z': 'v1.7.1' }, newest = H => H.firmware_built >= NEWEST;
/* up: the board answers. hurt: what keeps the receiver from working although it does. It stands at the first step that waits for it, and the steps above keep their ticks */
function beginning() {
  const on = S.mode !== 'demo' && !S.first && !S.sat_detection.some(r => r.step > 2); $('#v-now').classList.toggle('first', on); $('#p-first').hidden = !on; $('#p-up').hidden = on; if (!on) return;
  const H = S.health || {}, st = H.state, mute = st === 'no board' && /no answer on/.test(H.what), slowpoke = late(H), fine = st === 'error' && (!H.error || has(H.chip)), hurt = fine && !slowpoke && (H.error ? away(H).join('. ') : away(H)[1]), broken = st === 'no board' || st === 'error', there = mute || fine || st === 'stopped', alive = has(H.chip) && !['no board', 'error', 'stopped'].includes(st), up = alive || fine, clock = has(H.clock_ppm), n = S.sat_dwell.length, wait = 'waits for the steps above';
  const L = [['Board found', alive || there ? 'ok' : broken ? 'bad' : 'doing', alive ? `${chip(H)} on ${H.port}` : there ? `on ${H.port}` : broken ? trouble()[2] : 'looking for it'],
    ['Firmware answers', up ? 'ok' : there ? 'bad' : 'later', up ? `It can only receive. Attempts to send: ${H.tx_audit?.after_boot_blocked ?? 0}` : mute ? away(H)[1] : there ? H.what : wait],
    ['Fast enough', slowpoke ? 'bad' : !up ? 'later' : slow(H) ? 'warn' : has(H.looks_per_s) ? 'ok' : hurt ? 'later' : 'doing', slowpoke ? away(H)[1] : !up ? wait : has(H.looks_per_s) ? `${num(H.looks_per_s, 0)} snapshots per second${H.socket ? ` over ${H.socket}` : ''}${slow(H) ? `. ${faster(H)}` : ''}` : 'the first recording tells'],
    ...(S.site.set ? [] : [['Your place is missing', 'bad', 'Write LAT and LON into the file .env, then start again. Without them no satellite gets a name. They stay on this computer.']]),
    ['Clock set', assumed(H) ? 'warn' : clock ? 'ok' : hurt ? 'bad' : alive ? 'doing' : 'later', assumed(H) ? ASSUMED : !clock && hurt ? hurt : clock ? `its crystal is ${num(Math.abs(H.clock_ppm))} ppm off, and that is corrected` : alive ? 'It listens to a phone mast to correct its crystal. That takes about a minute if one is strong. If none can be read, it takes about 6 minutes on a Raspberry Pi 5, and over half an hour on a much slower computer.' : wait],
    ['Searching for satellites', clock && hurt ? 'bad' : clock && alive ? 'doing' : 'later', clock && hurt ? hurt : n ? `${n < 200 ? plural(n, 'look') : 'more than 200 looks'} so far` : clock && alive ? 'the first look is on its way' : wait],
    ['First satellite', 'later', (clock && alive && K && nextHigh()) || 'A pass takes 3 to 4 minutes. Give it some hours before you judge your window.']];
  put($('#first-n'), `${L.filter(q => q[1] === 'ok').length} of ${L.length} done`); rows($('#steps'), L, q => q[0], q => el('li', '', el('b', '', q[0]), el('span')), (li, q) => { li.className = q[1]; put(li.lastChild, q[2]); });
}

/* ---- one satellite: how do we know? c: from the sky, if it is still there. r: the decode that it is about. old: what the records say about it (new.js) ---- */
let follow = null;
function sheet(title, ...kids) { follow = null; $('#sheet-body').replaceChildren(el('h2', '', title), ...kids.filter(Boolean)); if (!$('#sheet').open) $('#sheet').showModal(); }
const facts = F => { const d = el('dl'); for (const [k, v] of F) if (has(v) && v !== '') d.append(el('dt', '', k), el('dd', '', v)); return d; }, raw = o => el('details', '', el('summary', '', 'Raw data'), el('pre', '', JSON.stringify(o, null, 2)));
/* the names of the networks in one broadcast. Codes without a name are left out if another one has a name: the raw data has all of them */
const networks = L => { const N = [...new Set(L.map(p => S.names.networks[p]).filter(Boolean))]; return N.length ? N : L; }, strong = v => `${v < 15 ? 'weak' : v < 28 ? 'medium' : v < 42 ? 'strong' : 'very strong'} (${num(v)} \u03C3)`;
const stamp = t => `${new Date(t * 1000).toLocaleDateString('en-GB', { day: 'numeric', month: 'short', timeZone: 'UTC' })}, ${utc(t * 1000).slice(0, 5)}`;
const MODULE = 'That is a receiver of its own: the radio of the ESP32 does not reach down to the frequencies of navigation satellites.';
function placelessSheet(m) { sheet('Heard by your GPS module', el('p', '', m), el('h3', '', 'How do we know?'), el('p', '', `Your GPS module hears them. ${MODULE}`), el('h3', '', 'Where are they?'), el('p', '', 'This page cannot tell yet: the orbits of these satellites are not here. They come from the internet, once a day.'), raw(K.gnss)); }
function craft(c, r, old) {
  if (!S) return; const name = c?.name || r?.match?.name || old?.name || unnamed(r), k = c && K.craft[c.name], at = c && where(c); r ||= S.sat_detection.filter(q => q.match?.name === name && recent(q)).reduce((a, b) => !a || b.step >= a.step ? b : a, null);
  const step = c?.heard?.step || r?.step || old?.step || (c?.heard ? null : 1), top = el('p', 'cap', [k?.[4], k?.[3]].filter(Boolean).join(', ')), place = at && el('p'), read = r && el('span');
  /* what goes on while the sheet is open: how long ago it was read, and where the satellite stands */
  const move = () => { if (r) put(read, `${utc(Date.parse(r.ts_utc))} UTC, ${ago(r.ts_utc)} ago`); const q = at && K.up.find(o => o.name === name), a = q && where(q); if (a && a.el > 0) put(place, `${side(a.az)}, ${num(a.el, 0)}\u00B0 up, ${whole(a.km)} km away, ${whole(q.alt)} km high`); };
  const live = (...kids) => { sheet(name, top, place, ...kids); follow = move; move(); };
  if (c?.heard?.tier === 'module') return live(el('h3', '', 'How do we know?'), el('p', '', `Your GPS module hears it. ${MODULE}`), raw(c));
  /* the first step speaks of now. A satellite that has set, or a signal that names none, needs other words */
  const then = c ? '' : r?.match?.name || old ? 'It was above your horizon at that moment, by its public orbit.' : 'Satellites were above your horizon at that moment, by their public orbits.';
  const ladder = el('ul', `ladder ${step > 4 ? 'decoded' : 'carrier'}`, ...S.ladder.map(([w, t, open], i) => el('li', i < step ? 'on' : '', el('b', '', w), !i && then || (i === step - 1 && open ? `${t} ${open}` : t))));
  if (c?.g === 'sxm') { put(top, `${c.members.length} satellites that share these frequencies, high above the equator`); return live(el('h3', '', 'How do we know?'), ladder, c.heard && el('p', '', c.heard.note), c.members.length && facts(c.members.map(q => [q.name, `${side(q.az)}, ${num(q.el, 0)}\u00B0 up`])), raw(c)); }
  /* two marks stand beside the ladder: they are no steps of it */
  const M = [], sib = r?.sib1, also = S.others?.[r?.match?.norad]; if (r && step < 4 && r.could_be > 1) M.push(['carrier', 'Ambiguous', `${r.could_be} satellites were above your horizon at that moment. It may have been any of them.`]); if (also && Math.floor(Date.parse(r.ts_utc) / 6e5) === also[1]) M.push(['decoded', 'Also reported by others', `${plural(also[0], 'other public station')} read it within the same ten minutes.`]);
  live(el('h3', '', 'How do we know?'), ladder, M.length ? el('ul', 'marks', ...M.map(([tone, w, t]) => el('li', tone, el('b', '', w), t))) : null,
    r && el('h3', '', 'What the board measured'), r && facts([['Read', read], ['Signal', strong(r.mib_sigma)], ['Drift', `${num(r.drift_hz_s, 0)} Hz every second${Math.abs(r.drift_hz_s) >= 25 ? ', so it moves' : ''}`], ['Network', sib && networks(sib.plmns).join(', ')], ['Its number', sib ? String(sib.enb_id) : 'not read: the signal was too short or too weak'], ['Why this verdict', r.match?.why]]),
    old && el('h3', '', 'In your records'), old && facts([['First read', `${stamp(old.first)} UTC`], ['Last read', `${stamp(old.last)} UTC`], ['How often', plural(old.n, 'time')], ['Best signal', has(old.db) && `${num(old.db)} dB, with the distance taken out`]]), (r || c) && raw(r || c));
}

/* ---- one mast: who sends, how strong, and how far it was read ---- */
const broadcast = c => S.cell_sib1.findLast(q => q.fc_mhz === c.fc_mhz && q.pci === c.pci), sender = c => { const q = broadcast(c); return q ? networks(q.plmns).join(', ') : c.tier === 'MIB' ? 'Network unknown' : 'Unknown mast'; }, level = c => has(c.snr_db) && c.snr_db > -99 ? c.snr_db : null;      /* -99 dB: the decoder could not tell (docs/DECODERS.md) */
function mast(c) {
  const q = broadcast(c), heard = el('span'), width = has(c.bw_mhz) ? `${num(c.bw_mhz, c.bw_mhz % 1 ? 1 : 0)} MHz` : '';
  sheet(sender(c), el('p', 'cap', `${c.tech}, ${num(c.fc_mhz, 2)} MHz`), el('h3', '', 'What the board measured'), facts([['Network', q ? networks(q.plmns).join(', ') : 'not read'], ['Its codes', q && q.plmns.join(', ')], ['Strength', level(c) === null ? 'could not be told' : `${num(c.snr_db)} dB, compared with the noise`], ['Cell number', has(c.pci) && String(c.pci)], ['Width', width], ['Heard', heard],
    ['How far it was read', q ? 'up to its network' : c.tier === 'MIB' ? 'up to its width' : 'only its timing signals']]), raw({ ...c, sib1: q || null })); follow = () => put(heard, `${utc(Date.parse(c.ts_utc))} UTC, ${ago(c.ts_utc)} ago`); follow();
}

/* ---- the bands ---- */
const BANDS = { '2400-2484': 'Wi-Fi, Bluetooth', '2200-2290': 'Space telemetry', '2320-2345': 'SiriusXM', '5745-5825': 'Wi-Fi, 5.8 GHz' }, RAMP = [[0, 0, 0], [6, 30, 44], [10, 90, 104], [28, 180, 140], [230, 220, 120], [255, 255, 245]];
const ramp = x => { const f = Math.min(.9999, Math.max(0, x)) * (RAMP.length - 1), i = Math.floor(f); return RAMP[i].map((v, k) => v + (RAMP[i + 1][k] - v) * (f - i)); }, tint = (x, a) => `rgba(${ramp(x).map(Math.round).join()},${a})`, middle = L => L.slice().sort((a, b) => a - b)[L.length >> 1];
let band = '2400-2484', sweeps = [], sweepsOf = '', pointer = null;
function canvas(c) { const d = Math.min(devicePixelRatio || 1, 2), w = c.clientWidth, h = c.clientHeight; if (c.width !== Math.round(w * d) || c.height !== Math.round(h * d)) { c.width = Math.round(w * d); c.height = Math.round(h * d); } const g = c.getContext('2d'); g.setTransform(d, 0, 0, d, 0, 0); g.clearRect(0, 0, w, h); return [g, w, h]; }
/* what people know in a band: channels, masts that were found, the carriers of SiriusXM. [MHz, name] */
function marks(b) {
  if (band === '2400-2484') return [[2412, 'Wi-Fi 1'], [2437, 'Wi-Fi 6'], [2462, 'Wi-Fi 11']]; if (band === '2320-2345') return [[2330.2, 'Sirius'], [2335.3, 'XM'], [2342.2, 'XM']];
  const M = new Map(), end = b.f0_mhz + b.step_mhz * (b.avg_db.length - 1); for (const c of S.cell) if (c.fc_mhz >= b.f0_mhz && c.fc_mhz <= end) { const s = broadcast(c); if (s || !M.has(c.fc_mhz)) M.set(c.fc_mhz, s ? networks(s.plmns)[0] : c.tech); } return [...M];
}
/* which of the three Wi-Fi channels that do not overlap is the quietest, in the last sweep */
function wifi(b) { const L = (b?.channels?.wifi || []).filter(q => [1, 6, 11].includes(q[0]) && q[4]).sort((a, z) => a[2] - z[2]), [a, z] = [L[0], L.at(-1)], busy = q => Math.round(q[2]); return L.length < 3 || busy(a) === busy(z) ? '' : `Wi-Fi around you: channel ${a[0]} is the quietest (busy in ${busy(a)} of 100 looks), channel ${z[0]} the busiest (${busy(z)}).`; }
function spectrum() {
  const c = $('#spectrum'); if (!c.clientWidth) return; const b = S?.bands[band], [g, w, h] = canvas(c), [p, W, H] = canvas($('#fall')), rem = parseFloat(getComputedStyle(document.documentElement).fontSize), L = 3.9 * rem, B = h - 1.75 * rem, T = 1.7 * rem; g.font = p.font = `${.875 * rem}px -apple-system, BlinkMacSystemFont, "Segoe UI", Inter, system-ui, sans-serif`; g.fillStyle = p.fillStyle = '#8D9095'; g.textAlign = p.textAlign = 'left'; $('#tip').hidden = true;
  if (!b?.avg_db || b.avg_db.length < 2) { g.fillText('This band has not been swept yet', 0, h / 2); put($('#spec-cap'), ''); put($('#spec-note'), ''); return; }
  const n = b.avg_db.length, quiet = b.ctl_db ? middle(b.ctl_db) : b.avg_db.slice().sort((a, z) => a - z)[Math.floor(n / 10)], f = k => b.f0_mhz + k * b.step_mhz, lo = Math.min(-1, Math.floor(Math.min(...b.avg_db, ...(b.ctl_db || [])) - quiet)), hi = Math.max(10, Math.ceil(Math.max(...b.peak_db) - quiet) + 1), x = k => L + (w - L) * k / (n - 1), y = v => T + (B - T) * (hi - (v - quiet)) / (hi - lo), at = q => x((q - b.f0_mhz) / b.step_mhz);
  put($('#spec-cap'), `swept ${ago(b.ts_utc)} ago`); put($('#spec-note'), band === '2400-2484' ? wifi(b) : ''); g.textBaseline = 'middle'; g.lineWidth = 1;
  for (let v = 0; v < hi; v += hi - lo > 34 ? 10 : 5) { g.strokeStyle = v ? '#15181D' : '#2B3038'; g.beginPath(); g.moveTo(L, y(v + quiet)); g.lineTo(w, y(v + quiet)); g.stroke(); g.fillText(v ? `+${v} dB` : 'quiet', 0, y(v + quiet)); }
  const width = f(n - 1) - f(0), step = [1, 2, 5, 10, 20, 50].find(s => width / s < w / (4.4 * rem)) || 50; g.textAlign = 'center'; for (let q = Math.ceil(f(0) / step) * step; q <= f(n - 1); q += step) if (at(q) > L + rem && at(q) < w - rem) g.fillText(q, at(q), h - .6 * rem);
  const trace = d => { g.beginPath(); d.forEach((v, k) => k ? g.lineTo(x(k), y(v)) : g.moveTo(x(k), y(v))); }, fill = g.createLinearGradient(0, T, 0, B); [[0, .82, .62], [.45, .62, .42], [1, .3, .1]].forEach(([s, r, a]) => fill.addColorStop(s, tint(r, a)));
  g.lineJoin = 'round'; g.strokeStyle = '#4A5562'; trace(b.peak_db); g.stroke(); trace(b.avg_db); g.lineTo(w, B); g.lineTo(L, B); g.closePath(); g.fillStyle = fill; g.fill();
  if (b.ctl_db) { g.setLineDash([5, 4]); g.strokeStyle = '#7B818A'; trace(b.ctl_db); g.stroke(); g.setLineDash([]); } g.strokeStyle = '#F2F2F0'; g.lineWidth = 1.8; trace(b.avg_db); g.stroke();
  g.fillStyle = '#FF7A66'; const own = b.lines.filter(q => q.internal); for (const q of own) g.fillRect(at(q.freq_mhz) - 1.5, B - 7, 3, 7); $('#spur-key').hidden = !own.length; $('#ctl-key').hidden = !b.ctl_db;
  let free = L; for (const [q, name] of marks(b).sort((a, z) => a[0] - z[0])) { const X = at(q), t = g.measureText(name).width / 2, m = Math.min(Math.max(X, L + t), w - t); if (X < L || X > w || m - t < free) continue; free = m + t + 10; g.strokeStyle = '#3A4049'; g.lineWidth = 1; g.beginPath(); g.moveTo(X, T - 2); g.lineTo(X, y(Math.max(...b.avg_db.slice(Math.max(0, Math.round((q - b.f0_mhz) / b.step_mhz) - 2), Math.round((q - b.f0_mhz) / b.step_mhz) + 3))) - 5); g.stroke(); g.fillStyle = '#D5D7D9'; g.fillText(name, m, T - .85 * rem); }
  if (pointer !== null && pointer > L) { const k = Math.min(n - 1, Math.max(0, Math.round((pointer - L) / (w - L) * (n - 1)))), t = $('#tip'); g.strokeStyle = '#F2F2F0'; g.lineWidth = 1; g.globalAlpha = .5; g.beginPath(); g.moveTo(x(k), T); g.lineTo(x(k), B); g.stroke(); g.globalAlpha = 1; g.fillStyle = '#F2F2F0'; g.beginPath(); g.arc(x(k), y(b.avg_db[k]), 4, 0, 7); g.fill(); t.hidden = false; t.replaceChildren(el('b', '', `${num(f(k), b.step_mhz < .5 ? 2 : 1)} MHz`), `  ${b.avg_db[k] - quiet >= .5 ? `${num(b.avg_db[k] - quiet)} dB over the quiet level` : 'quiet'}`); t.style.left = `${Math.min(w - t.offsetWidth / 2, Math.max(t.offsetWidth / 2, x(k)))}px`; }
  const R = sweepsOf === band ? sweeps.filter(r => r[1].length === n) : [], flat = R.flatMap(r => r[1]).sort((a, z) => a - z); if (!flat.length) return; const z0 = flat[Math.floor(flat.length * .1)], z1 = Math.max(z0 + 8, flat[Math.floor(flat.length * .995)]), im = new ImageData(n, R.length), tall = Math.min(H, R.length * .5 * rem);
  R.slice().reverse().forEach((r, i) => r[1].forEach((v, k) => im.data.set([...ramp((v - z0) / (z1 - z0)), 255], (i * n + k) * 4))); const o = document.createElement('canvas'); o.width = n; o.height = R.length; o.getContext('2d').putImageData(im, 0, 0); p.imageSmoothingEnabled = false; p.drawImage(o, L, 0, W - L, tall); p.textBaseline = 'top'; p.fillText('now', 0, 0); if (tall > 2.6 * rem) { p.textBaseline = 'bottom'; p.fillText(ago(R[0][0]), 0, tall); }
}
async function history(k) { try { const r = await get(`api/history?band=${encodeURIComponent(k)}`); if (band === k) { sweeps = r.filter(q => Array.isArray(q[1])); sweepsOf = k; } } catch { /* the next sweep brings it */ } }
async function pick(k) { band = k; pointer = null; press($('#spec-band'), k); spectrum(); await history(k); spectrum(); }
function bandbar() {
  const C = S.choices.filter(c => c.includes('-')), box = $('#spec-band'); if ([...box.children].map(b => b.dataset.v).join() === C.join()) return; if (!C.includes(band)) band = C[0];
  box.replaceChildren(...C.map(k => { const b = el('button', '', BANDS[k] || 'Phone masts', el('small', '', `${k.replace('-', '\u2013')} MHz`)); b.type = 'button'; b.dataset.v = k; b.onclick = () => pick(k); return b; })); press(box, band);
}

/* ---- masts, Bluetooth, satellite radio, add-ons: name, a bar, and how long ago ---- */
/* share: how much of the bar is filled, 0 to 1. null: nobody knows, so there is no bar */
const line = () => el('li', '', el('p', '', el('span'), el('small')), el('span', 'bar-line', el('i')), el('span', 'end'));
function bar(li, name, small, share, end, old) { const [p, b, z] = li.children; put(p.firstChild, name); put(p.lastChild, small); p.lastChild.hidden = !small; b.style.visibility = share === null ? 'hidden' : ''; b.firstChild.style.width = `${Math.round(100 * Math.min(1, Math.max(0, share)))}%`; put(z, end); li.classList.toggle('old', !!old); }
/* the bar of a mast goes from -30 dB to +10 dB: a real antenna gets something between -27 and a little above 0 */
function lists() {
  const M = new Map(); for (const c of S.cell) M.set(`${c.tech} ${c.fc_mhz} ${c.pci}`, c); const C = [...M.values()].sort((a, b) => recent(b) - recent(a) || (level(b) ?? -99) - (level(a) ?? -99)).slice(0, 8), which = c => [c.tech === '5G NR' ? '5G' : c.tech, `${num(c.fc_mhz, c.fc_mhz % 1 ? 1 : 0)} MHz`, has(c.pci) && `cell ${c.pci}`].filter(Boolean).join(', ');      /* two cells of one mast have the same name and often the same frequency */
  put($('#cell-cap'), C.length ? 'how strong, and when' : ''); rows($('#cells'), C, c => `${c.tech} ${c.fc_mhz} ${c.pci}`, () => { const li = line(), p = li.firstChild; li.onclick = () => mast(li.of); p.tabIndex = 0; p.setAttribute('role', 'button'); p.onkeydown = e => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); li.click(); } }; return li; }, (li, c) => bar(li, sender(c), which(c), level(c) === null ? null : (level(c) + 30) / 40, ago(c.ts_utc), !recent(c)), 'No phone mast found yet');
  const B = new Map(), R = S.ble.filter(recent); for (const r of R) for (const [k, n] of r.companies) B.set(k, (B.get(k) || 0) + n); const top = [...B].sort((a, b) => b[1] - a[1]).slice(0, 8), most = top[0]?.[1] || 1;
  put($('#ble-cap'), top.length ? 'packets in the last hour, by maker' : ''); rows($('#ble'), top, q => q[0], line, (li, [k, n]) => bar(li, S.names.makers[k] || `Maker number ${k}`, '', n / most, whole(n)), 'No packets in the last hour'); $('#p-ble').title = 'Counted by maker. Addresses are never read out.';
  const x = S.bands['2320-2345'], P = (S.sdars || []).filter(recent), sx = x?.control ? x.carriers.map(q => ({ k: q.service, name: q.service.split(' ')[0], mhz: q.service.match(/[\d.]+(?= MHz)/)?.[0], share: q.excess_db / 8, end: `${num(q.excess_db)} dB`, t: x.ts_utc })) : (P.at(-1)?.carriers || []).map(q => ({ k: String(q.mhz), name: q.service.split(' ')[0], mhz: String(q.mhz), share: q.found ? 1 : 0, end: q.found ? 'proven' : 'not proven', t: P.at(-1).ts_utc }));
  $('#p-sx').hidden = !radio(); if (radio()) { put($('#sx-cap'), sx.length ? `${x?.control ? 'how strong' : 'by their modulation'}, ${ago(sx[0].t)} ago` : ''); rows($('#sx'), sx, q => q.k, line, (li, q) => bar(li, q.name === 'XM' ? 'XM satellites' : 'Sirius satellites', `${q.mhz} MHz`, q.share, q.end, since(q.t) > 3600), x ? 'This board has no antenna switch, so it needs a proof of another kind. It looks every 8 minutes.' : 'This band has not been swept yet'); }
  $('#p-add').hidden = !S.addons.length; if (S.addons.length) rows($('#add'), S.addon.slice().reverse().slice(0, 12), r => `${r.ts_utc} ${r.title}`, line, (li, r) => bar(li, r.title, [r.source, has(r.freq_mhz) && `${num(r.freq_mhz, 3)} MHz`, r.detail].filter(Boolean).join(', '), null, ago(r.ts_utc)), `Waiting for ${S.addons.join(', ')}`);
}

/* ---- the station itself ---- */
async function pause(on) { await post('api/rx/pause', { paused: on }); await state(); }
/* the area of four characters that a place is in, as in observatory/guests.py, and its size in km */
function area(lat, lon) { const x = (lon + 180) % 360, y = Math.min(lat + 90, 179.999), A = n => String.fromCharCode(65 + Math.floor(n)); return { name: `${A(x / 20)}${A(y / 10)}${Math.floor(x % 20 / 2)}${Math.floor(y % 10)}`, km: [110, Math.round(22.26 * Math.cos((Math.floor(y) - 89.5) * D)) * 10] }; }
/* one word for the receiver, and the sentence behind it */
function fitness() {
  const H = S.health || {}, bad = trouble(); if (bad) return bad; if (!H.state) return ['carrier', 'Starting', 'It has not said anything yet.'];
  if (slow(H)) return ['carrier', 'Healthy, but slow', `It delivers ${num(H.looks_per_s)} snapshots per second${H.socket ? ` over ${H.socket}` : ''}. ${faster(H)}. More snapshots find more satellites.`];
  if (assumed(H)) return ['carrier', 'Healthy, but its clock is a guess', ASSUMED];
  return ['decoded', 'Healthy', `It listens, its clock is ${has(H.clock_ppm) ? 'corrected' : 'being set'}, and it has never tried to send.`];
}
/* a public report in words, and letter by letter */
function report(r) {
  const a = r.grid && area((r.grid.charCodeAt(1) - 65) * 10 + +r.grid[3] - 89.5, (r.grid.charCodeAt(0) - 65) * 20 + r.grid[2] * 2 - 179);
  return [facts([['Window', `ten minutes, until ${utc((r.slot + 1) * 6e5).slice(0, 5)} UTC`], ['Looks', whole(r.dwells)], ['Signals', whole(r.detections)], ['Satellites', `${r.catalog_ids.length}, by catalogue number`], ['Your area', a ? `${a.name}, about ${a.km[0]} by ${a.km[1]} km` : 'not in it'], ['GPS module', r.gnss && 'the satellites that it hears'], ['SiriusXM', r.siriusxm && 'carrier energy, not decoded']]),
    el('details', '', el('summary', '', 'Letter by letter'), el('pre', '', Object.entries(r).map(([k, v]) => `${JSON.stringify(k)}: ${JSON.stringify(v)}`).join('\n'))), el('p', 'cap', 'Never in it: your place, cell numbers, Doppler, or an exact time.')];
}
let told = '';
function sharing() {
  const m = S.member_sharing || {}, q = m.last_report, open = $('#public').textContent, t = JSON.stringify([open, m, S.sharing]); if (t === told) return; told = t; const w = $('#sh-word'); put(w, open); w.className = `verdict ${{ Public: 'decoded', Preview: 'carrier' }[open] || ''}`;
  put($('#sh-why'), { Private: 'Nothing about this station leaves this computer.', Preview: 'Nothing is sent. Below is what would become public.', Public: 'This station is on the public map of ListenToSpace.com.' }[open]);
  $('#sharing').replaceChildren(...(q ? [el('h3', '', open === 'Preview' ? 'This would become public' : q.accepted ? 'The last public report' : 'The last report, which was not accepted'), ...report(q.report)] : open === 'Private' ? [] : [el('p', 'cap', `No report yet: ${m.state}.`)]), ...(S.sharing.on ? [facts([['Your own network', `${S.sharing.status}, place: ${S.sharing.precision}`]])] : []));
}
function station() {
  const H = S.health || {}, A = H.tx_audit, fit = S.sat_detection.filter(r => r.match?.agree).at(-1)?.match.agree, [tone, name, why] = fitness(); put($('#fit'), name); $('#fit').className = `verdict ${tone}`; put($('#fit-why'), why);
  const F = [['State', (STATE[H.state] || ['Starting'])[0]], ['Now', doing(H)], ['Board', H.port === 'synthetic' ? 'none: every signal of this demo is invented' : H.state === 'no board' ? H.what || `no answer at ${H.port}` : [chip(H), H.port].filter(Boolean).join(' on ')], ['Firmware', has(H.firmware_built) ? BUILT[H.firmware_built] || `built on ${stamp(Date.parse(H.firmware_built) / 1000)} UTC` : null], ['Speed', has(H.looks_per_s) ? `${num(H.looks_per_s)} snapshots per second${H.socket ? ` over ${H.socket}` : ''}${H.looks_per_s < .85 * own(H) ? `. ${faster(H)}` : ''}` : null], ['Chip temperature', has(H.die_temp_c) ? `${num(H.die_temp_c)} \u00B0C` : null], ['Clock', has(H.clock_ppm) ? `${num(H.clock_ppm)} ppm off${H.clock ? `, ${H.clock}` : ''}` : 'not measured yet'], ['Antenna', H.antenna_switch === false ? 'fixed, no switch, so nothing to compare with' : null],
    ['Names that fit the sky', fit ? `${fit[0]} of ${fit[1]}` : null], ['Attempts to send', A ? A.after_boot_blocked ? `${A.after_boot_blocked} blocked` : 'none since the board started' : null], ['Band plan', { EU: 'EU, ITU Region 1', APAC: 'APAC, ITU Region 3', AU: 'Australia' }[S.region]]];
  const sign = JSON.stringify(F), box = $('#facts'), f = $('#focus'); if (box.said !== sign) { box.said = sign; box.replaceChildren(...facts(F).childNodes); } if ([...f.options].map(o => o.value).join() !== S.choices.join()) f.replaceChildren(...S.choices.map(c => { const o = el('option', '', c === 'auto' ? 'all bands in turn' : c.includes('-') ? `${BANDS[c] || 'Phone masts'}, ${c} MHz` : `satellites, ${c} MHz`); o.value = c; return o; })); if (document.activeElement !== f) f.value = S.focus; put($('#pause'), S.paused ? 'Resume' : 'Pause'); sharing();
  const net = S.network !== 'off' && S.network !== 'demo'; $('#p-net').hidden = !net; if (net) { put($('#net-cap'), S.network); rows($('#net'), N, q => q.id || q.name, line, (li, q) => bar(li, q.name, `${plural(q.cells, 'cell')}, best ${num(q.best_sigma, 0)} \u03C3`, q.best_sigma / 60, ago(q.last_seen)), 'No stations'); }
}
$('#links').append(...[['tv', 'Living-room screen', 'for a TV or a second monitor'], ['kiosk', 'Wall screen', 'for an old tablet'], ['api/export/passes.csv', 'Satellites that were read', 'as a table'], ['api/export/towers.csv', 'Phone masts that were heard', 'as a table'], ['api/export/compare.csv?split=6h', 'Last 6 hours against the 6 before', 'as a table']].map(([to, name, what]) => { const a = el('a', '', name); a.href = to; if (!to.startsWith('api')) { a.target = '_blank'; a.rel = 'noopener'; } return el('li', '', a, el('span', 'cap', what)); }));

/* ---- photo frame and kiosk: what all of them show is set here ---- */
let F = null, seen = 0; const PLACES = [['kiosk', 'Full-screen page, for a tablet, a phone or a second monitor'], ['api/frame.png', 'Picture, for photo frames, e-ink and Home Assistant'], ['api/frame.bmp', 'The same as BMP, for small ESP32 displays']];
function frame() {
  for (const b of $('#fr-form').querySelectorAll('button')) { const k = b.dataset.k || b.parentNode.dataset.k; b.setAttribute('aria-pressed', b.dataset.k ? F[k] : String(F[k]) === b.dataset.v); }
  const p = $('#fr-pace'), t = $('#fr-title'); if (document.activeElement !== p) p.value = F.refresh_s; put($('#fr-pace-o'), `${p.value} s`); if (document.activeElement !== t) t.value = F.title; const [w, h] = F.preset.split('x'), i = $('#fr-img'); i.width = w; i.height = h; i.src = `api/frame.png?at=${Date.now()}`; seen = Date.now();
}
async function set(q) { const a = await post('api/kiosk/config', q); if (!a.error) { delete a.error; F = a; frame(); } put($('#fr-note'), a.error ? `Not saved: ${a.error}` : 'Saved. Kiosk screens follow within seconds, pictures at their next visit.'); }
/* the clipboard interface exists only on https and on localhost; in a home network the old way does it */
async function copy(text) { try { await navigator.clipboard.writeText(text); return true; } catch { const t = el('textarea', '', text); t.readOnly = true; t.style.cssText = 'position:fixed;top:0;opacity:0'; document.body.append(t); t.select(); t.setSelectionRange(0, text.length); let ok = false; try { ok = document.execCommand('copy'); } catch { /* not allowed: say so */ } t.remove(); return ok; } }
$('#frame').ontoggle = async () => { if ($('#frame').open) try { F = await get('api/kiosk/config'); frame(); } catch { put($('#fr-note'), 'The observatory does not answer'); } };
$('#fr-form').onsubmit = e => e.preventDefault(); $('#fr-form').onclick = e => { const b = e.target.closest('button'); if (!b || !F) return; const k = b.dataset.k || b.parentNode.dataset.k; set({ [k]: b.dataset.k ? !F[k] : k === 'rotate' ? +b.dataset.v : b.dataset.v }); };
$('#fr-pace').oninput = e => put($('#fr-pace-o'), `${e.target.value} s`); $('#fr-pace').onchange = e => set({ refresh_s: +e.target.value }); $('#fr-title').onchange = e => e.target.checkValidity() ? set({ title: e.target.value.trim() }) : put($('#fr-note'), `Title: ${e.target.title}`);
$('#fr-urls').append(...PLACES.map(([p, what]) => { const u = new URL(p, location.href.split('#')[0]).href, b = el('button', '', 'Copy'); b.type = 'button'; b.setAttribute('aria-label', `Copy ${u}`); b.onclick = async () => { put(b, await copy(u) ? 'Copied' : 'Select it by hand'); setTimeout(() => put(b, 'Copy'), 2000); }; return el('li', '', el('code', '', u), el('span', 'cap', what), b); }));
if (/^(localhost|127\.|\[::1\])/.test(location.hostname)) $('#fr-urls').append(el('li', 'cap', 'These addresses work only on this computer. To let a frame in your network reach them, start the observatory with --host 0.0.0.0 and open this page under the address of this computer.'));

/* ---- which page is shown, and the rhythm of it all ---- */
const VIEWS = ['now', 'new', 'aim', 'station'], watchers = []; let current = '';
function view() {
  const v = VIEWS.includes(location.hash.slice(1)) ? location.hash.slice(1) : 'now'; if (v === current) return; current = v; for (const k of VIEWS) $(`#v-${k}`).hidden = k !== v; for (const a of $('#nav').children) a.hash === `#${v}` ? a.setAttribute('aria-current', 'page') : a.removeAttribute('aria-current');
  scrollTo(0, 0); if (S) { sky(); spectrum(); } watchers.forEach(f => f(v));
}
async function state() {
  try { S = await get('api/state'); skew = S.now * 1000 - Date.now(); contact = now(); lost = false; } catch { if (contact && now() - contact > 8000) lost = true; if (S) { header(); hero(); } else if (!contact) put($('#h-name'), 'The observatory does not answer'); return; }
  if (S.ui_rev && uiRev && S.ui_rev !== uiRev) { location.reload(); return; } uiRev = S.ui_rev || uiRev;
  bandbar(); const t = S.bands[band]?.ts_utc; if (t && (sweepsOf !== band || t !== sweeps.at(-1)?.[0])) await history(band); header(); hero(); beginning(); figures(); lists(); station(); spectrum();
}
const skyload = async () => { K = await get('api/sky'); sky(); }, stations = async () => { N = await get('api/stations'); dome?.setStations(N); };
const every = (f, ms) => { let busy = false; return setInterval(async () => { if (document.hidden || busy) return; busy = true; try { await f(); } catch { /* state() says when the server is gone */ } finally { busy = false; } }, ms); };
window.Observatory = { $, el, put, get, post, now, span, num, whole, canvas, rows, plural, press, rungs, utc, stamp, area, chip, slow, own, newest, faster, state: () => S, show: old => craft(K?.up.find(q => q.name === old.name), null, old), onView: f => { watchers.push(f); if (current) f(current); } };
$('#kinds').onclick = e => { const v = e.target.dataset?.v; if (!v) return; all = v === 'all'; press($('#kinds'), v); sky(); };
$('#sky-mode').onclick = e => { const v = e.target.dataset?.v; if (!v) return; press($('#sky-mode'), v); $('#sky-zoom').hidden = v !== 'globe'; dome?.setMode(v); reserve(); }; $('#sky-zoom').onclick = e => e.target.dataset?.v && dome?.zoomPreset(e.target.dataset.v);
$('#up-more').onclick = () => { unfolded = !unfolded; list(); }; $('#net-show').onclick = () => { location.hash = '#now'; $('#sky-mode [data-v=globe]').click(); dome?.zoomPreset('meo'); };
$('#focus').onchange = async e => { await post('api/rx/focus', { band: e.target.value }); await state(); }; $('#pause').onclick = () => S && pause(!S.paused); $('#sheet').onclick = e => { if (e.target === $('#sheet')) $('#sheet').close(); }; $('#sheet').onclose = () => dome?.lock(null);
$('#spectrum').onpointermove = e => { pointer = e.offsetX; spectrum(); }; $('#spectrum').onpointerleave = () => { pointer = null; spectrum(); };
addEventListener('hashchange', view); addEventListener('resize', () => { if (S) { spectrum(); list(); reserve(); } }); setInterval(() => put($('#clock'), `${utc(now())} UTC`), 1000);
view(); (async () => {
  await state(); await stations().catch(() => {}); await skyload().catch(() => {}); every(state, 3000); every(skyload, 15000); every(async () => { list(); if (S) hero(); if ($('#sheet').open) follow?.(); }, 1000); every(stations, 60000); setTimeout(() => skyload().catch(() => {}), 4000);
  every(async () => { if ($('#frame').open && F && Date.now() - seen > F.refresh_s * 1000) { F = await get('api/kiosk/config'); frame(); } }, 5000);
})();
})();

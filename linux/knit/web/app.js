'use strict';
// Any device with a browser as a member of Knit: it lends what it has and shows or plays what others lend.
const $ = i => document.getElementById(i), el = (t, p = {}, ...c) => { const e = Object.assign(document.createElement(t), p); e.append(...c); return e };
const mem = { get: k => { try { return localStorage.getItem('knit.' + k) } catch { return null } }, set: (k, v) => { try { v == null ? localStorage.removeItem('knit.' + k) : localStorage.setItem('knit.' + k, v) } catch { } } };
let id = mem.get('id'); if (!id) { id = 'web-' + [...crypto.getRandomValues(new Uint8Array(10))].map(x => x.toString(16).padStart(2, '0')).join(''); mem.set('id', id) }
const guess = () => { const a = navigator.userAgent; return (/iPhone/.test(a) ? 'iPhone' : /iPad|Macintosh/.test(a) && navigator.maxTouchPoints > 1 ? 'iPad' : /TV|Tizen|Web0S/.test(a) ? 'TV' : /Windows/.test(a) ? 'Windows computer' : /Mac/.test(a) ? 'Mac' : /Android/.test(a) ? 'Android device' : /CrOS/.test(a) ? 'Chromebook' : 'Computer') };
let main = null, me = null, board = [], n = 0, wake = null, tries = 0; const waits = {}, lent = {}, played = {};
const hello = o => ({ id, name: mem.get('name') || guess(), key: mem.get('key'), what: 'browser', ...o });
function line(h, got, gone) {
  const s = new WebSocket(`wss://${location.host}/ws`); s.binaryType = 'arraybuffer'; s.onopen = () => s.send(JSON.stringify(hello(h))); s.onmessage = e => got(typeof e.data == 'string' ? JSON.parse(e.data) : e.data, s); s.onclose = () => gone && gone(s); s.tell = o => { if (s.readyState == 1) s.send(JSON.stringify(o)) }; return s
}
function say(t) { $('note').textContent = t || ''; $('note').hidden = !t; clearTimeout(say.t); if (t) say.t = setTimeout(() => say(''), 7000) }
// joining
function join(why) {
  $('board').hidden = true; $('join').hidden = false; $('say').textContent = why || ''; $('me').value = mem.get('name') || guess(); const c = location.hash.slice(1); if (/^\d{6}$/.test(c)) { $('code').value = c; $('about').textContent = 'The code is filled in. Press Connect.'; history.replaceState(null, '', '/') }
}
$('f').onsubmit = e => {
  e.preventDefault(); mem.set('name', $('me').value.trim() || guess()); $('say').textContent = ''; sound(); let done = false;
  line({ code: $('code').value.replace(/\D/g, ''), key: undefined }, (m, s) => { done = true; if (m.ok) { mem.set('key', m.key); $('code').value = ''; start() } else $('say').textContent = 'That code does not work. On the laptop, show a new one.'; s.close() }, () => done || ($('say').textContent = 'The laptop does not answer.'))
};
function start() {
  $('join').hidden = true; $('board').hidden = false; $('name').textContent = 'Connecting…';
  main = line({ ch: 'main' }, m => {
    if (m.ok && !m.t) { me = m.me; tries = 0; $('name').textContent = m.name; $('dot').className = 'dot on'; tell() }
    else if (m.ok === false && !m.t) { if (m.forgotten) { mem.set('key', null); main.onclose = null; join('The laptop does not know this device any more.') } }
    else if (m.t == 'board') { board = m.v; draw() } else if (m.t == 'all') { window.stored && stored(m) } else if (m.t == 'ping') main.tell({ t: 'pong', v: m.v }); else if (m.t == 'done') { const f = waits[m.n]; delete waits[m.n]; f && f(m) } else if (m.t == 'do') order(m)
  }, () => { $('dot').className = 'dot'; $('name').textContent = 'Looking for the laptop…'; board = []; draw(); if (mem.get('key')) setTimeout(start, Math.min(8000, 500 * ++tries)) })
}
const ask = (act, v, to = 'laptop') => new Promise(r => { waits[++n] = r; main.tell({ t: 'do', to, act, v, n }) });
// what this device has
let ctx = null, mics = [], cams = [], outs = [], open = new Set(JSON.parse(mem.get('open') || '[]')), screen_ = null, gone = '';
const canFilm = 'VideoEncoder' in window && 'VideoFrame' in window, canShow = 'VideoDecoder' in window, touch = matchMedia('(pointer: coarse)').matches && !matchMedia('(pointer: fine)').matches;
async function sound() {
  if (!ctx) { ctx = new AudioContext({ sampleRate: 48000, latencyHint: 'interactive' }); ctx.ready = ctx.audioWorklet.addModule('/sound.js') } if (ctx.state != 'running') await Promise.race([ctx.resume(), new Promise(r => setTimeout(r, 400))]); await ctx.ready; needTap(); return ctx
}
function needTap() { if (ctx && ctx.state != 'running') { say('Tap anywhere to let this device play sound.'); } }
addEventListener('pointerdown', () => { if (main) sound() }); addEventListener('keydown', () => { if (main && ctx && ctx.state != 'running') sound() });
async function look() {
  let l = []; try { l = await navigator.mediaDevices.enumerateDevices() } catch { } const of = (k, other) => l.filter(d => d.kind == k && d.deviceId && d.deviceId != 'communications').filter((d, i, a) => d.deviceId != 'default' || a.length == 1).map((d, i) => ({ id: d.deviceId, name: d.label.replace(/\s*\([0-9a-f]{4}:[0-9a-f]{4}\)$/, '') || other + (i ? ' ' + (i + 1) : '') }));
  mics = open.has('mic') ? of('audioinput', 'Microphone') : []; cams = open.has('cam') && canFilm ? of('videoinput', 'Camera') : []; outs = 'setSinkId' in AudioContext.prototype ? of('audiooutput', 'Loudspeaker') : []; tell(); draw()
}
navigator.mediaDevices && navigator.mediaDevices.addEventListener('devicechange', look);
const pads = () => [...(navigator.getGamepads ? navigator.getGamepads() : [])].filter(Boolean);
function ports() {
  const p = [...mics.map((d, i) => ({ id: 'mic:' + d.id, kind: 'mic', name: d.name, main: !i })), ...cams.map((d, i) => ({ id: 'cam:' + d.id, kind: 'cam', name: d.name, main: !i }))]; if (screen_) p.push({ id: 'screen', kind: 'cam', name: 'Shared screen', main: false });
  if (open.has('keys')) p.push({ id: 'keys', kind: 'keys', name: 'Keyboard', main: true }, { id: 'mouse', kind: 'mouse', name: 'Mouse', main: true }); for (const g of pads()) p.push({ id: 'pad:' + g.index, kind: 'pad', name: g.id.replace(/\s*\(.*/, '') || 'Controller', main: false });
  p.push({ id: 'speaker', kind: 'speaker', name: 'Loudspeaker', main: true }, ...outs.map(d => ({ id: 'speaker:' + d.id, kind: 'speaker', name: d.name, main: false }))); if (canShow) p.push({ id: 'show', kind: 'show', name: 'screen', main: true }); return p
}
let told = ''; function tell() { if (main) main.tell({ t: 'state', v: { ports: ports(), w: innerWidth, h: innerHeight } }) }
addEventListener('gamepadconnected', () => { tell(); draw() }); addEventListener('gamepaddisconnected', () => { tell(); draw() });
async function turn(k, on) {
  if (k == 'screen') { if (!on) { screen_ && screen_.getTracks().forEach(t => t.stop()); screen_ = null } else try { screen_ = await navigator.mediaDevices.getDisplayMedia({ video: { frameRate: 30 }, audio: false }); screen_.getTracks()[0].onended = () => { screen_ = null; tell(); draw() } } catch { say('No screen was chosen.') } tell(); draw(); return }
  if (on && k != 'keys') try { (await navigator.mediaDevices.getUserMedia(k == 'mic' ? { audio: true } : { video: true })).getTracks().forEach(t => t.stop()) } catch (e) { say(e.name == 'NotFoundError' ? 'There is none on this device.' : 'The browser did not allow it. Look at the sign beside the address.'); draw(); return }
  on ? open.add(k) : open.delete(k); mem.set('open', JSON.stringify([...open])); if (!on) for (const p in lent) if (p.startsWith(k)) lent[p].stop(); await look()
}
// orders from the hub
async function order(m) {
  const yes = (ok, s = '') => main.tell({ t: 'done', n: m.n, ok, say: s }), p = m.port || '';
  try {
    if (m.act == 'lend') { if (p == 'keys' || p == 'mouse') { hold.on.add(p); hold.to = m.who; hold.show(); yes(true) } else if (p.startsWith('pad:')) { hold.on.add(p); padding(); yes(true) } else { yes(true); p.startsWith('mic:') ? await lendMic(m) : await lendCam(m) } }
    else if (m.act == 'lendoff') { hold.on.delete(p); hold.on.has('keys') || hold.on.has('mouse') || hold.end() } else if (m.act == 'borrow') { yes(true); borrow(m) } else if (m.act == 'view') { yes(true); see(m.v) } else if (m.act == 'say') { yes(true); say(m.v) } else yes(false, 'A page in the browser cannot do that.')
  } catch (e) { console.warn(e); line({ ch: 'wire', sid: m.sid }, () => { }).addEventListener('open', function () { this.tell({ no: e.name == 'NotAllowedError' ? 'The browser there did not allow it.' : 'It did not start there.' }); this.close() }) }
}
async function lendMic(m) {
  const c = await sound(), st = await navigator.mediaDevices.getUserMedia({ audio: { deviceId: { exact: m.port.slice(4) }, channelCount: 1, echoCancellation: mem.get('raw') != '1', noiseSuppression: mem.get('raw') != '1', autoGainControl: mem.get('raw') != '1' } }), src = c.createMediaStreamSource(st), g = new AudioWorkletNode(c, 'grab', { numberOfOutputs: 0 });
  const stop = () => { st.getTracks().forEach(t => t.stop()); src.disconnect(); s.close(); if (lent[m.port] && lent[m.port].s == s) delete lent[m.port]; draw() }, s = line({ ch: 'wire', sid: m.sid }, () => { }, stop); s.addEventListener('open', () => { s.tell({ audio: 48000, ch: 1 }); src.connect(g) }); g.port.onmessage = e => { if (s.readyState == 1 && s.bufferedAmount < 40000) s.send(e.data) }; st.getTracks()[0].onended = stop; lent[m.port] = { stop, s }; draw()
}
async function lendCam(m) {
  const scr = m.port == 'screen', st = scr ? screen_.clone() : await navigator.mediaDevices.getUserMedia({ video: { deviceId: { exact: m.port.slice(4) }, width: { ideal: 1280 }, height: { ideal: 720 }, frameRate: { ideal: 30, max: 30 } } }), v = el('video', { muted: true, playsInline: true, srcObject: st }); await v.play();
  let enc = null, w = 0, h = 0, idr = true, live = true, last = -1, up = false; const stop = () => { live = false; st.getTracks().forEach(t => t.stop()); try { enc && enc.close() } catch { } s.close(); if (lent[m.port] && lent[m.port].s == s) delete lent[m.port]; draw() }, s = line({ ch: 'wire', sid: m.sid }, a => { if (Array.isArray(a) && a[0] == 'idr') idr = true }, stop); s.addEventListener('open', () => { up = true });
  const out = c => { const b = new Uint8Array(9 + c.byteLength), d = new DataView(b.buffer); d.setUint8(0, c.type == 'key' ? 1 : 0); d.setBigUint64(1, BigInt(Math.round(c.timestamp))); c.copyTo(b.subarray(9)); if (s.readyState == 1) s.send(b) };
  const one = async () => {
    if (!live) return; const W = v.videoWidth & ~1, H = v.videoHeight & ~1;
    if (up && W && s.bufferedAmount < 300000 && (!enc || enc.encodeQueueSize < 2)) {
      const z = Math.min(1, 1920 / Math.max(W, H)), a = Math.round(W * z / 2) * 2, b = Math.round(H * z / 2) * 2;
      if (a != w || b != h) { w = a; h = b; if (enc) enc.close(); enc = new VideoEncoder({ output: out, error: e => { console.warn(e); stop() } }); const conf = { codec: w * h > 1280 * 720 ? 'avc1.42E028' : 'avc1.42E01F', width: w, height: h, bitrate: 4e6, framerate: 30, latencyMode: 'realtime', avc: { format: 'annexb' } }; if (!(await VideoEncoder.isConfigSupported(conf)).supported) { s.tell({ no: 'This browser cannot send pictures.' }); stop(); return } enc.configure(conf); s.tell({ size: [w, h], turn: 0 }); idr = true }
      const t = performance.now(); if (t - last > 28 || idr) { const f = new VideoFrame(v, { timestamp: Math.round(t * 1000) }); enc.encode(f, { keyFrame: idr }); f.close(); idr = false; last = t }
    } next()
  }, next = () => { if (v.requestVideoFrameCallback && !document.hidden) { let did = false; const go = () => { if (!did) { did = true; one() } }; v.requestVideoFrameCallback(go); setTimeout(go, 200) } else setTimeout(one, 33) }; next(); st.getTracks()[0].onended = stop; lent[m.port] = { stop, s }; draw()
}
async function borrow(m) {
  const c = await sound(); let own = null, node = null; const s = line({ ch: 'wire', sid: m.sid }, a => {
    if (a instanceof ArrayBuffer) node && node.port.postMessage(a, [a]); else if (a.audio) (async () => { let k = c; if (m.port != 'speaker') { own = k = new AudioContext({ sampleRate: 48000 }); await k.setSinkId(m.port.slice(8)); await k.audioWorklet.addModule('/sound.js') } node = new AudioWorkletNode(k, 'play', { numberOfInputs: 0, outputChannelCount: [2], processorOptions: { ch: a.ch, hz: a.audio } }); node.connect(k.destination); played[m.port] = node })().catch(e => { console.warn(e); s.close() })
  }, () => { node && node.disconnect(); own && own.close(); if (played[m.port] == node) delete played[m.port] }); needTap()
}
// keyboard, mouse and controller of this device for another one
const CODE = {}; 'Escape Digit1 Digit2 Digit3 Digit4 Digit5 Digit6 Digit7 Digit8 Digit9 Digit0 Minus Equal Backspace Tab KeyQ KeyW KeyE KeyR KeyT KeyY KeyU KeyI KeyO KeyP BracketLeft BracketRight Enter ControlLeft KeyA KeyS KeyD KeyF KeyG KeyH KeyJ KeyK KeyL Semicolon Quote Backquote ShiftLeft Backslash KeyZ KeyX KeyC KeyV KeyB KeyN KeyM Comma Period Slash ShiftRight NumpadMultiply AltLeft Space CapsLock F1 F2 F3 F4 F5 F6 F7 F8 F9 F10 NumLock ScrollLock Numpad7 Numpad8 Numpad9 NumpadSubtract Numpad4 Numpad5 Numpad6 NumpadAdd Numpad1 Numpad2 Numpad3 Numpad0 NumpadDecimal'.split(' ').forEach((k, i) => CODE[k] = i + 1);
Object.assign(CODE, { IntlBackslash: 86, F11: 87, F12: 88, NumpadEnter: 96, ControlRight: 97, NumpadDivide: 98, PrintScreen: 99, AltRight: 100, Home: 102, ArrowUp: 103, PageUp: 104, ArrowLeft: 105, ArrowRight: 106, End: 107, ArrowDown: 108, PageDown: 109, Insert: 110, Delete: 111, AudioVolumeMute: 113, AudioVolumeDown: 114, AudioVolumeUp: 115, Pause: 119, MetaLeft: 125, MetaRight: 126, ContextMenu: 127, MediaTrackNext: 163, MediaPlayPause: 164, MediaTrackPrevious: 165 });
const hold = {
  on: new Set(), to: '', keys: new Set(), dx: 0, dy: 0, sx: 0, sy: 0, due: false,
  show() { $('holdto').textContent = 'Working on ' + this.to; $('holdnote').textContent = 'Click here to begin.'; $('hold').style.display = 'flex'; $('hold').focus() },
  end() { $('hold').style.display = 'none'; this.free(); document.exitPointerLock && document.exitPointerLock(); navigator.keyboard && navigator.keyboard.unlock && navigator.keyboard.unlock() },
  put(port, ...l) { if (this.on.has(port)) main.tell({ t: 'hands', port, v: l }) }, free() { for (const k of this.keys) this.put('keys', ['c', k, false]); this.keys.clear() }, live: () => $('hold').style.display == 'flex',
  key(e) { if (!this.live()) return; e.preventDefault(); const c = CODE[e.code]; if (!c || e.repeat) return; if (e.type == 'keydown' && e.code == 'KeyK' && e.ctrlKey && e.altKey) { this.end(); say('Back here. Unplug it below, or press "Go on".'); draw(); return } e.type == 'keydown' ? this.keys.add(c) : this.keys.delete(c); this.put('keys', ['c', c, e.type == 'keydown']) },
  soon() { if (this.due) return; this.due = true; setTimeout(() => { this.due = false; this.flush() }, 8) }, flush() { const l = []; if (this.dx || this.dy) l.push(['m', this.dx, this.dy]); if (this.sx || this.sy) l.push(['s', this.sx, this.sy]); this.dx = this.dy = this.sx = this.sy = 0; l.length && this.put('mouse', ...l) }
};
addEventListener('keydown', e => hold.key(e), true); addEventListener('keyup', e => hold.key(e), true); addEventListener('blur', () => hold.free()); const H = $('hold');
H.onclick = async () => { if (!document.pointerLockElement) { try { await H.requestPointerLock({ unadjustedMovement: true }) } catch { try { await H.requestPointerLock() } catch { } } navigator.keyboard && navigator.keyboard.lock && document.documentElement.requestFullscreen && document.documentElement.requestFullscreen().then(() => navigator.keyboard.lock()).catch(() => { }); $('holdnote').textContent = '' } };
document.addEventListener('pointerlockchange', () => { if (!document.pointerLockElement && hold.live()) $('holdnote').textContent = 'Click here to go on with the mouse.' });
H.onmousemove = e => { if (document.pointerLockElement) { hold.dx += e.movementX; hold.dy += e.movementY; hold.soon() } }; const B = { 0: 1, 1: 2, 2: 3, 3: 8, 4: 9 }; let pressed = new Set(); H.onmousedown = H.onmouseup = e => { e.preventDefault(); const d = e.type == 'mousedown'; if (d && !document.pointerLockElement) return; if (!d && !pressed.has(e.button)) return; d ? pressed.add(e.button) : pressed.delete(e.button); hold.flush(); hold.put('mouse', ['b', B[e.button] || 1, d]) }; H.oncontextmenu = e => e.preventDefault(); const lines = e => e.deltaMode == 1 ? 6 : .15; H.addEventListener('wheel', e => { e.preventDefault(); hold.sx += e.deltaX * lines(e); hold.sy += e.deltaY * lines(e); hold.soon() }, { passive: false });
const PADB = ['a', 'b', 'x', 'y', 'lb', 'rb', 'lt', 'rt', 'back', 'start', 'ls', 'rs', 'du', 'dd', 'dl', 'dr', 'guide']; let padOld = {}, padOn = false;
function padding() { if (padOn) return; padOn = true; const go = () => { const all = [...hold.on].filter(p => p.startsWith('pad:')); if (!all.length) { padOn = false; padOld = {}; return } for (const p of all) { const g = navigator.getGamepads()[+p.slice(4)]; if (!g) continue; const now = {}; PADB.forEach((b, i) => { const x = g.buttons[i]; if (!x) return; if (b == 'lt' || b == 'rt') now[b] = +x.value.toFixed(3); else if (b[0] != 'd') now[b] = x.pressed ? 1 : 0 }); const d = i => g.buttons[i] && g.buttons[i].pressed ? 1 : 0; now.hx = d(15) - d(14); now.hy = d(13) - d(12);['lx', 'ly', 'rx', 'ry'].forEach((a, i) => { const v = g.axes[i] || 0; now[a] = Math.abs(v) < .06 ? 0 : +v.toFixed(3) }); const o = padOld[p] || {}, l = []; for (const k in now) if (now[k] !== o[k]) l.push(['j', k, now[k]]); padOld[p] = now; l.length && hold.put(p, ...l) } requestAnimationFrame(go) }; go() }
// the picture of another device, whole window
let seen = null; const V = $('view');
function see(o) {
  if (seen) seen.end(); const lap = o.of == 'laptop' && !o.port, cam = !!o.port; let dec = null, w = 0, h = 0, ended = false, need = true; const pic = $('pic'), g = pic.getContext('2d', { alpha: false, desynchronized: true }); V.style.display = 'block'; $('wait').hidden = false; $('wait').textContent = 'Connecting…'; navigator.wakeLock && navigator.wakeLock.request('screen').then(x => wake = x).catch(() => { });
  const q = { ch: 'screen', of: o.of, mode: o.mode || 'screen', fps: 60, rate: 12000, w: 1080 }; if (cam) q.port = o.port; if (o.mode == 'extra') { const r = Math.min(devicePixelRatio || 1, 2); q.w = Math.min(2560, Math.round(innerWidth * r / 8) * 8); q.h = Math.min(1600, Math.round(innerHeight * r / 2) * 2) } else if (lap) delete q.w;
  const s = line(q, a => {
    if (!(a instanceof ArrayBuffer)) { if (a.ok === false) { $('wait').textContent = a.say || 'It was not allowed.'; $('wait').hidden = false; ended = true } if (a.veil) { $('wait').textContent = a.veil; $('wait').hidden = false } else if ('veil' in a) $('wait').hidden = true; if (a.size) { [w, h] = a.size; const t = a.turn || 0; if (dec && dec.state != 'closed') dec.close(); const sw = t == 90 || t == 270; pic.width = sw ? h : w; pic.height = sw ? w : h; dec = new VideoDecoder({ output: f => { g.setTransform(1, 0, 0, 1, 0, 0); if (t || a.mirror) { g.translate(pic.width / 2, pic.height / 2); g.rotate(t * Math.PI / 180); if (a.mirror) g.scale(-1, 1); g.drawImage(f, -w / 2, -h / 2, w, h) } else g.drawImage(f, 0, 0, w, h); f.close(); shown++; $('wait').hidden = true }, error: e => { console.warn(e); need = true; s.tell(['idr']) } }); dec.configure({ codec: 'avc1.640033', optimizeForLatency: true }); need = true } return }
    s.tell(['ack', 1]); const k = new Uint8Array(a, 0, 1)[0] != 0; if (!dec) return; if (dec.state == 'closed') return; if (need && !k) return; if (dec.decodeQueueSize > 8 && !k) { need = true; s.tell(['idr']); return } need = false; dec.decode(new EncodedVideoChunk({ type: k ? 'key' : 'delta', timestamp: performance.now() * 1000, data: new Uint8Array(a, 9) }))
  }, () => { if (seen === me_) { if (!ended) $('wait').textContent = 'It has ended.'; $('wait').hidden = false } });
  const put = (...a) => s.tell(a), hands = l => main.tell({ t: 'do', to: 'laptop', act: 'hands', v: l, n: 0 }), at = e => { const b = pic.getBoundingClientRect(), z = Math.min(b.width / pic.width, b.height / pic.height), c = v => Math.max(0, Math.min(1, v)); return [c((e.clientX - b.left - (b.width - pic.width * z) / 2) / (pic.width * z)), c((e.clientY - b.top - (b.height - pic.height * z) / 2) / (pic.height * z))] }, down = new Set(), off = new AbortController(), on = (t, f) => V.addEventListener(t, f, { signal: off.signal, passive: false }); let idle = 0; const still = () => { V.classList.remove('idle'); clearTimeout(idle); idle = setTimeout(() => V.classList.add('idle'), 2500) }; still();
  on('pointermove', e => { still(); if (cam || e.target.closest('nav')) return; const p = at(e); if (e.pointerType == 'mouse' && lap) put('p', ...p); else if (down.has(e.pointerId)) put('t', e.pointerId % 10, 'm', ...p) }); on('pointerdown', e => { still(); if (cam || e.target.closest('nav')) return; e.preventDefault(); V.setPointerCapture(e.pointerId); down.add(e.pointerId); const p = at(e); if (e.pointerType == 'mouse' && lap) { put('p', ...p); put('b', B[e.button] || 1, true) } else put('t', e.pointerId % 10, 'd', ...p) }); for (const t of ['pointerup', 'pointercancel']) on(t, e => { if (!down.delete(e.pointerId)) return; if (e.pointerType == 'mouse' && lap) put('b', B[e.button] || 1, false); else put('t', e.pointerId % 10, 'u') }); on('wheel', e => { e.preventDefault(); if (!cam) put('s', e.deltaX * lines(e), e.deltaY * lines(e), false) }); on('contextmenu', e => e.preventDefault());
  const held = new Set(), keyed = e => { if (cam || e.target.closest && e.target.closest('nav')) return; if (e.type == 'keydown' && e.code == 'KeyK' && e.ctrlKey && e.altKey) { me_.end(); return } if (lap) { const c = CODE[e.code]; if (!c || e.repeat) return; e.preventDefault(); e.type == 'keydown' ? held.add(c) : held.delete(c); hands([['c', c, e.type == 'keydown']]) } else if (e.type == 'keydown') { const X = { Enter: 0xff0d, Backspace: 0xff08, Delete: 0xffff, Tab: 0xff09, ArrowLeft: 0xff51, ArrowUp: 0xff52, ArrowRight: 0xff53, ArrowDown: 0xff54, Escape: 0xff1b, Home: 0xff50, End: 0xff57 }; e.preventDefault(); if (X[e.key]) put('k', X[e.key], 1); else if (e.key.length == 1 && !e.ctrlKey && !e.metaKey) put('x', e.key) } }; addEventListener('keydown', keyed, { signal: off.signal }); addEventListener('keyup', keyed, { signal: off.signal });
  let shown = 0; const me_ = seen = { end() { ended = true; held.size && hands([...held].map(c => ['c', c, false])); off.abort(); s.close(); dec && dec.state != 'closed' && dec.close(); V.style.display = 'none'; wake && wake.release(); wake = null; if (seen === me_) seen = null; document.fullscreenElement && document.exitFullscreen() }, count: () => shown }
}
$('vend').onclick = () => seen && seen.end(); $('vfull').onclick = () => document.fullscreenElement ? document.exitFullscreen() : V.requestFullscreen && V.requestFullscreen();
// the board
const KIND = [['cam', 'Cameras'], ['mic', 'Microphones'], ['sound', 'Sound'], ['out', 'Sound'], ['screen', 'Screens'], ['keys', 'Keyboards, mice, controllers'], ['mouse', 'Keyboards, mice, controllers'], ['pad', 'Keyboards, mice, controllers']];
function dialog(title, items) { const d = $('ask'); d.replaceChildren(el('b', { textContent: title }), ...items.map(([t, f]) => el('button', { textContent: t, onclick: () => { d.close(); f() } })), el('button', { textContent: 'Cancel', onclick: () => d.close() })); d.showModal() }
async function plug(r, c) { say('Connecting…'); sound(); const m = await ask('plug', { from: c.from || r.from, to: c.to, via: c.via }); say(m.ok ? m.say : m.say || 'It did not work.') }
function draw() {
  const mine = [['mic', 'Microphone', !!navigator.mediaDevices], ['cam', 'Camera', !!navigator.mediaDevices && canFilm], ['screen', 'Screen', canFilm && !!(navigator.mediaDevices && navigator.mediaDevices.getDisplayMedia)], ['keys', 'Keyboard and mouse', !touch]].filter(x => x[2]);
  $('mine').replaceChildren(...mine.map(([k, t]) => { const on = k == 'screen' ? !!screen_ : open.has(k), used = Object.keys(lent).some(p => p.startsWith(k)); return el('div', { className: 'row' }, el('div', {}, el('b', { textContent: t }), el('small', { textContent: used ? 'In use now' : on ? 'Others can use it while this page is open' : 'Not lent' })), el('button', { textContent: on ? 'Stop' : 'Lend', className: on ? '' : 'go', onclick: () => turn(k, !on) })) }));
  const groups = new Map(); for (const [k, t] of KIND) for (const r of board) if (r.kind == k) { groups.has(t) || groups.set(t, []); groups.get(t).push(r) }
  $('all').replaceChildren(...[...groups].flatMap(([t, l]) => [el('h2', { textContent: t }), el('div', { className: 'card' }, ...l.map(r => el('div', { className: 'row' }, el('div', {}, el('b', { textContent: r.name }), el('small', { textContent: r.from[0] == me ? 'This device' : r.of }), ...r.now.map(x => el('div', { className: 'chip' + (x.on ? '' : ' off') }, el('span', { textContent: x.text + (x.on ? '' : ': ' + x.say) }), ...(r.from[0] == me && x.on && (r.kind == 'keys' || r.kind == 'mouse') && !hold.live() ? [el('button', { textContent: 'Go on', onclick: () => hold.show() })] : []), el('button', { className: 'x', textContent: '✕', ariaLabel: 'Unplug', onclick: () => ask('unplug', x.key) })))), r.can.length ? el('button', { className: 'x', textContent: '+', ariaLabel: `Use ${r.name} of ${r.of}`, onclick: () => dialog(`${r.name} of ${r.of}`, r.can.sort((a, b) => (b.to[0] == me) - (a.to[0] == me)).map(c => [c.text, () => plug(r, c)])) }) : '')))]))
}
$('more').onclick = () => dialog('Settings', [['Use this screen as a second screen of the laptop', () => see({ of: 'laptop', mode: 'extra' })], ['See and use the laptop here', () => see({ of: 'laptop' })], [mem.get('raw') == '1' ? 'Microphone: for calls' : 'Microphone: natural, for music', () => mem.set('raw', mem.get('raw') == '1' ? null : '1')], ['Disconnect this device', () => { mem.set('key', null); main.onclose = null; main.close(); join('') }]]);
Object.assign(window, { knit: { get seen() { return seen }, lent, played, get board() { return board }, ask, see, plug } });
if (mem.get('key')) { start(); look() } else join('')

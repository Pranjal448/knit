// The storage of every device, pendrives as well: look, open, download, upload, copy from one to another.
let devs = [], jobs = [], at = null, list = [], chosen = new Set(), carry = null, asked = 0, sending = null;
const big = n => n >= 1e9 ? (n / 1e9).toFixed(1) + ' GB' : n >= 1e6 ? (n / 1e6).toFixed(n < 1e7 ? 1 : 0) + ' MB' : n >= 1e3 ? Math.round(n / 1e3) + ' kB' : n + ' B';
const title = d => d.id == me ? 'This device' : d.name;
function stored(m) {
  devs = m.devices.filter(d => d.on && d.id != me && d.what != 'browser'); jobs = m.jobs || [];
  $('stores').replaceChildren(...devs.map(d => el('div', { className: 'row' }, el('div', {}, el('b', { textContent: d.name }), el('small', { textContent: (d.state.drives || []).length ? 'With ' + d.state.drives.map(x => x.name).join(', ') : 'Shared folders' })), el('button', { textContent: 'Open', onclick: () => go(d) }))));
  $('jobs').replaceChildren(...jobs.filter(j => j.state == 'on').map(j => el('div', { className: 'card' }, el('div', { className: 'row' }, el('div', {}, el('b', { textContent: j.name }), el('small', { textContent: j.state == 'on' ? `${big(j.done)} of ${big(j.size)}` : j.say || '' }), el('progress', { max: Math.max(1, j.size), value: j.done })), el('button', { textContent: 'Stop', onclick: () => main.tell({ t: 'stop', id: j.id }) })))));
  for (const j of jobs) if (j.id[0] == 'h' && j.state != 'on' && !seenjobs.has(j.id)) { seenjobs.add(j.id); if (j.by == me) { word(j.say); if (at && at.dev.id == j.to) load() } }
}
const seenjobs = new Set();
const word = t => { $('fsay').textContent = t || ''; if (!$('board').hidden) say(t) };
function go(d) { at = { dev: d, way: [] }; $('board').hidden = true; $('files').hidden = false; scrollTo(0, 0); load() }
function back() { chosen.clear(); if (at.way.length) { at.way.pop(); load() } else { at = null; $('files').hidden = true; $('board').hidden = false } }
const here = () => at.way.length ? at.way[at.way.length - 1].path : '';
async function load() {
  const k = ++asked; $('fname').textContent = at.way.length ? at.way[at.way.length - 1].name : at.dev.name; $('fnew').hidden = $('fup').hidden = !at.way.length; bar(); const m = await ask('ls', { path: here() }, at.dev.id); if (k != asked || !at) return;
  list = (m.d || []).sort((a, b) => !!b.dir - !!a.dir || a.name.localeCompare(b.name)); chosen.clear(); if (!m.ok) word(m.say || 'That did not work.'); else word(list.length ? '' : m.say || 'This folder is empty.'); rows(); bar()
}
function rows() {
  $('flist').hidden = !list.length; $('flist').replaceChildren(...list.slice(0, 2000).map(x => {
    const small = x.root ? (x.space ? `${big(x.free)} free of ${big(x.space)}` : '') : [x.dir ? 'Folder' : big(x.size || 0), x.when ? new Date(x.when * 1000).toLocaleDateString() : ''].filter(Boolean).join(', '), r = el('div', { className: 'row' });
    if (!x.root) r.append(el('input', { type: 'checkbox', ariaLabel: 'Choose ' + x.name, checked: chosen.has(x), onclick: e => { e.stopPropagation(); chosen.has(x) ? chosen.delete(x) : chosen.add(x); bar() } }));
    r.append(el('div', {}, el('b', { textContent: (x.kind == 'drive' ? 'Drive: ' : '') + x.name }), el('small', { textContent: small }))); if (x.eject) r.append(el('button', { textContent: 'Eject', onclick: async e => { e.stopPropagation(); word('Writing what is left…'); const m = await ask('eject', { path: x.path }, at.dev.id); await load(); word(m.say) } }));
    if (!x.dir) r.append(el('button', { textContent: 'Download', onclick: e => { e.stopPropagation(); fetchit(x) } })); r.onclick = () => x.dir ? (at.way.push(x), load()) : openit(x); return r
  }))
}
async function link(x) { const m = await ask('ticket', { of: at.dev.id, path: x.path, name: x.name, mime: x.mime }); if (!m.ok) { word(m.say); return null } return `/get/${m.d}/${encodeURIComponent(x.name)}` }
async function fetchit(x) { const u = await link(x); if (!u) return; const a = el('a', { href: u, download: x.name + (x.dir ? '.zip' : '') }); document.body.append(a); a.click(); a.remove() }
async function openit(x) {
  const k = (x.mime || '').split('/')[0]; if (!['image', 'video', 'audio'].includes(k)) return fetchit(x); const u = await link(x); if (!u) return;
  const d = $('peek'), v = k == 'image' ? el('img', { src: u, alt: x.name }) : Object.assign(document.createElement(k), { src: u, controls: true, autoplay: true, playsInline: true }); d.replaceChildren(el('b', { textContent: x.name }), v, el('button', { textContent: 'Download', onclick: () => fetchit(x) }), el('button', { textContent: 'Close', onclick: () => d.close() })); d.onclose = () => { d.replaceChildren() }; d.showModal()
}
function bar() {
  const b = [], add = (t, f, go) => b.push(el('button', { textContent: t, className: go ? 'go' : '', onclick: f })), l = [...chosen];
  if (carry) { if (at.way.length) add((carry.move ? 'Move ' : 'Copy ') + (carry.items.length == 1 ? carry.items[0].name : carry.items.length + ' things') + ' here', put, true); add('Not now', () => { carry = null; bar() }) }
  else if (l.length) {
    add('Copy…', () => lift(l, false), true); add('Move…', () => lift(l, true)); if (l.length == 1) add('Rename', () => words('New name', l[0].name, async t => done(await ask('rename', { path: l[0].path, name: t }, at.dev.id))));
    if (at.dev.id == 'laptop' && l.every(x => x.dir) || l.every(x => !x.dir)) add('Download', async () => { for (const x of l) { await fetchit(x); await new Promise(r => setTimeout(r, 600)) } });
    add('Delete', () => dialog(`Delete ${l.length == 1 ? l[0].name : l.length + ' things'}?` + (at.dev.id == 'laptop' ? ' They go into the bin.' : ' Phones have no bin.'), [['Delete', async () => { for (const x of l) var m = await ask('trash', { path: x.path }, at.dev.id); done(m) }]]))
  } $('sbar').replaceChildren(...b); $('sbar').hidden = !b.length
}
async function done(m) { await load(); word(m.say) }
function lift(items, move) { carry = { from: at.dev.id, items: items.map(({ path, name, dir, size, mime }) => ({ path, name, dir, size, mime })), move }; chosen.clear(); rows(); bar(); word('Now go to the folder where it belongs, on any device, and press the button below.') }
async function put() { const c = carry; carry = null; bar(); const m = await ask('copy', { from: c.from, items: c.items, to: at.dev.id, folder: here(), move: c.move }); word(m.say) }
function words(head, old, f) { const d = $('ask'), i = el('input', { type: 'text', value: old, style: 'font-size:18px;letter-spacing:0;text-align:left', ariaLabel: head }), ok = () => { d.close(); i.value.trim() && f(i.value.trim()) }; i.onkeydown = e => { if (e.key == 'Enter') { e.preventDefault(); ok() } }; d.replaceChildren(el('b', { textContent: head }), i, el('button', { textContent: 'Keep', className: 'go', onclick: ok }), el('button', { textContent: 'Cancel', onclick: () => d.close() })); d.showModal(); i.select() }
function upload(files) {
  const dev = at.dev.id, folder = here(); sending = (sending || Promise.resolve()).then(async () => { let good = 0, why = ''; for (const f of files) { const m = await one(f, dev, folder, files.length); m.ok ? good++ : why = m.say } if (at) await load(); word(why || (good == 1 ? files[0].name + ' is there' : good + ' files are there')) })
}
const one = (f, dev, folder, count) => new Promise(res => {
  let over = false; const end = m => { if (!over) { over = true; res(m); s.close() } }, s = line({ ch: 'file', to: dev, name: f.name, size: f.size, mime: f.type, folder, count, left: 0 }, async m => {
    if (!m.go) return end(m); try { for (let i = 0; i < f.size && !over; i += 262144) { while (s.bufferedAmount > 4194304 && !over) await new Promise(r => setTimeout(r, 15)); if (over) return; s.send(await f.slice(i, i + 262144).arrayBuffer()); if (!(i % 5242880)) word(`${f.name}: ${big(i)} of ${big(f.size)}`) } s.tell({ end: 1, size: f.size }) } catch { end({ ok: false, say: 'The file cannot be read.' }) }
  }, () => end({ ok: false, say: 'The connection was lost.' }))
});
$('fback').onclick = back; $('fnew').onclick = () => words('Name of the folder', '', async t => done(await ask('mkdir', { path: here(), name: t }, at.dev.id))); $('fup').onclick = () => $('fpick').click(); $('fpick').onchange = e => { const l = [...e.target.files]; e.target.value = ''; l.length && upload(l) };
$('files').ondragover = e => e.preventDefault(); $('files').ondrop = e => { e.preventDefault(); const l = [...e.dataTransfer.files]; at && at.way.length && l.length && upload(l) };
Object.defineProperties(knit, Object.getOwnPropertyDescriptors({ go, load, lift, put, upload, link, get list() { return list }, get at() { return at }, chosen }));

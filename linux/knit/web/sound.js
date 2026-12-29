// Runs in the sound thread: "grab" makes 10 ms pieces of a microphone, "play" plays what comes with as little delay as goes without gaps.
registerProcessor('grab', class extends AudioWorkletProcessor {
  constructor() { super(); this.b = new Int16Array(480); this.n = 0 }
  process(i) { const c = i[0][0]; if (c) for (const v of c) { this.b[this.n++] = Math.max(-1, Math.min(1, v)) * 32767; if (this.n == 480) { this.port.postMessage(this.b.buffer.slice(0)); this.n = 0 } } return true }
});
registerProcessor('play', class extends AudioWorkletProcessor {
  constructor(o) { super(); this.ch = o.processorOptions.ch; this.step = o.processorOptions.hz / sampleRate; this.q = new Float32Array(1 << 17); this.w = 0; this.r = 0; this.want = 2400; this.on = false; this.calm = 0; this.port.onmessage = e => { const d = new Int16Array(e.data); for (const v of d) this.q[this.w++ & 131071] = v / 32768; const have = (this.w - this.r) / this.ch; if (have > this.want * 3 + 4800) this.r = this.w - this.want * this.ch } }
  process(_, o) {
    const out = o[0], n = out[0].length, need = Math.ceil(n * this.step) + 1; let have = (this.w - this.r) / this.ch;
    if (!this.on) { if (have < this.want) return true; this.on = true }
    if (have < need) { this.on = false; this.want = Math.min(9600, this.want * 1.5); this.calm = 0; return true }
    if (++this.calm > 4000 && this.want > 1500) { this.want *= .8; this.calm = 0 }
    let step = this.step * (have > this.want * 1.6 ? 1.004 : 1);
    this.p = this.p || 0; for (let k = 0; k < n; k++) { const i = Math.floor(this.p), f = this.p - i; for (let c = 0; c < out.length; c++) { const s = Math.min(c, this.ch - 1), a = this.q[this.r + i * this.ch + s & 131071], b = this.q[this.r + (i + 1) * this.ch + s & 131071]; out[c][k] = a + (b - a) * f } this.p += step }
    const i = Math.floor(this.p); this.r += i * this.ch; this.p -= i; return true
  }
});

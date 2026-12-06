class JingjingPcmCapture extends AudioWorkletProcessor {
  constructor() {
    super(); this.buffer = new Int16Array(4096); this.used = 0; this.frames = 0; this.stopped = false;
    this.port.onmessage = ({ data }) => { if (data.type === 'stop') this.finish(false); };
  }
  flush() {
    if (!this.used) return;
    const chunk = this.buffer.slice(0, this.used); this.port.postMessage({ type: 'chunk', buffer: chunk.buffer }, [chunk.buffer]); this.used = 0;
  }
  finish(limit) { if (!this.stopped) { this.stopped = true; this.flush(); } this.port.postMessage({ type: 'stopped', limit }); }
  process(inputs, outputs) {
    // Never forward input to the destination: output buffers remain silent.
    if (this.stopped) return true;
    const channels = inputs[0]; if (!channels?.length) return true;
    for (let i = 0; i < channels[0].length && this.frames < 960000; i++) {
      let value = 0; for (const channel of channels) value += channel[i] || 0;
      value = Math.max(-1, Math.min(1, value / channels.length));
      this.buffer[this.used++] = Math.round(value * (value < 0 ? 32768 : 32767)); this.frames++;
      if (this.used === this.buffer.length) this.flush();
    }
    if (this.frames >= 960000) this.finish(true);
    return true;
  }
}
registerProcessor('jingjing-pcm-capture', JingjingPcmCapture);

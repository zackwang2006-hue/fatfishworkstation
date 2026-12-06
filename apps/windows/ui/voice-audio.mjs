export const AUDIO_RATE = 16000;
export const AUDIO_MAX_SECONDS = 60;
export const AUDIO_MAX_BYTES = 2 * 1024 * 1024;

export function encodePcmWav(chunks, frames) {
  if (!Number.isSafeInteger(frames) || frames < 1 || frames > AUDIO_RATE * AUDIO_MAX_SECONDS) throw Error('VOICE_AUDIO_INVALID');
  const length = 44 + frames * 2;
  if (length > AUDIO_MAX_BYTES || chunks.reduce((n, c) => n + c.length, 0) !== frames || chunks.some(c => !(c instanceof Int16Array))) throw Error('VOICE_AUDIO_INVALID');
  const bytes = new Uint8Array(length), view = new DataView(bytes.buffer);
  const word = (offset, value) => { for (let i = 0; i < value.length; i++) bytes[offset + i] = value.charCodeAt(i); };
  word(0, 'RIFF'); view.setUint32(4, length - 8, true); word(8, 'WAVE'); word(12, 'fmt ');
  view.setUint32(16, 16, true); view.setUint16(20, 1, true); view.setUint16(22, 1, true);
  view.setUint32(24, AUDIO_RATE, true); view.setUint32(28, AUDIO_RATE * 2, true); view.setUint16(32, 2, true); view.setUint16(34, 16, true);
  word(36, 'data'); view.setUint32(40, frames * 2, true);
  let offset = 44;
  for (const chunk of chunks) for (const sample of chunk) { view.setInt16(offset, sample, true); offset += 2; }
  return bytes;
}

/** Explicit getUserMedia capture. Samples remain bounded in RAM until stop; no playback or persistent audio. */
export class PcmRecorder {
  constructor({ onProgress = () => {}, onLimit = () => {}, onError = () => {} } = {}) {
    this.onProgress = onProgress; this.onLimit = onLimit; this.onError = onError;
    this.generation = 0; this.active = false; this.chunks = []; this.frames = 0;
  }
  async start() {
    if (this.active) throw Error('VOICE_RECORDING_BUSY');
    this.active = true; const generation = ++this.generation;
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: { channelCount: 1, sampleRate: AUDIO_RATE, echoCancellation: true, noiseSuppression: true, autoGainControl: true }, video: false });
      if (!this.active || generation !== this.generation) { stream.getTracks().forEach(t => t.stop()); throw Error('VOICE_CAPTURE_CANCELLED'); }
      this.stream = stream;
      const context = new AudioContext({ sampleRate: AUDIO_RATE }); this.context = context;
      if (context.sampleRate !== AUDIO_RATE) throw Error('VOICE_SAMPLE_RATE_UNSUPPORTED');
      await context.audioWorklet.addModule(new URL('./voice-worklet.js', import.meta.url));
      if (!this.active || generation !== this.generation) throw Error('VOICE_CAPTURE_CANCELLED');
      const source = context.createMediaStreamSource(stream), node = new AudioWorkletNode(context, 'jingjing-pcm-capture', { numberOfInputs: 1, numberOfOutputs: 1, outputChannelCount: [1], channelCount: 1, channelCountMode: 'explicit' });
      this.source = source; this.node = node;
      node.port.onmessage = ({ data }) => {
        if (generation !== this.generation) return;
        if (data.type === 'chunk') {
          const chunk = new Int16Array(data.buffer);
          if (this.frames + chunk.length > AUDIO_RATE * AUDIO_MAX_SECONDS) { this.onError(Error('VOICE_AUDIO_TOO_LONG')); void this.cancel(); return; }
          this.chunks.push(chunk); this.frames += chunk.length; this.onProgress({ frames: this.frames, seconds: this.frames / AUDIO_RATE, bytes: 44 + this.frames * 2 });
        } else if (data.type === 'stopped') { this.stopResolve?.(); if (data.limit && !this.stopping) this.onLimit(); }
      };
      node.onprocessorerror = () => { this.onError(Error('VOICE_CAPTURE_FAILED')); void this.cancel(); };
      for (const track of stream.getTracks()) track.addEventListener('ended', () => { if (this.active && !this.stopping) { this.onError(Error('VOICE_DEVICE_LOST')); void this.cancel(); } });
      source.connect(node); node.connect(context.destination); // Worklet outputs silence; microphone audio is never played.
      await context.resume();
      if (!this.active || generation !== this.generation) throw Error('VOICE_CAPTURE_CANCELLED');
      this.timer = setTimeout(() => this.onLimit(), AUDIO_MAX_SECONDS * 1000);
      return { sample_rate: context.sampleRate, channels: 1, live_tracks: stream.getAudioTracks().filter(t => t.readyState === 'live').length };
    } catch (error) { if (generation === this.generation) await this.cancel(); throw error; }
  }
  async stop() {
    if (!this.active || this.stopping || !this.node) throw Error('VOICE_NOT_RECORDING');
    this.stopping = true; clearTimeout(this.timer); const generation = this.generation;
    try {
      await new Promise((resolve, reject) => {
        const timeout = setTimeout(() => reject(Error('VOICE_CAPTURE_FAILED')), 3000);
        this.stopResolve = () => { clearTimeout(timeout); resolve(); };
        this.node.port.postMessage({ type: 'stop' });
      });
      if (generation !== this.generation) throw Error('VOICE_CAPTURE_CANCELLED');
      const wav = encodePcmWav(this.chunks, this.frames);
      return { bytes: wav, duration_ms: Math.ceil(this.frames / 16), frames: this.frames };
    } finally { if (generation === this.generation) await this.cancel(); }
  }
  async cancel() {
    this.active = false; ++this.generation; clearTimeout(this.timer); this.stopResolve?.(); this.stopResolve = null;
    const tracks=this.stream?.getTracks()??[];for (const track of tracks) track.stop();
    this.source?.disconnect(); this.node?.disconnect(); this.node?.port.close();
    const context = this.context; this.context = null; this.stream = null; this.source = null; this.node = null;
    this.chunks = []; this.frames = 0; this.stopping = false;
    if (context && context.state !== 'closed') await context.close().catch(() => {});
    this.lastRelease={track_states:tracks.map(t=>t.readyState),context_state:context?.state??'closed',worklet_disconnected:true};
  }
}

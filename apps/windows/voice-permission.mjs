/** An armed, short-lived, audio-only permission grant for this application's top-level page. */
export class MicrophoneGate {
  constructor({ context, clock = Date.now }) { this.context = context; this.clock = clock; this.intent = null; }
  arm(id, binding) { this.intent = { id, binding: structuredClone(binding), expires_at: this.clock() + 15000 }; }
  clear() { this.intent = null; }
  valid() {
    const now = this.context(), armed = this.intent;
    return Boolean(armed && armed.expires_at >= this.clock() && now.configured && ['scope','epoch','credential_hash'].every(key => now[key] === armed.binding[key]));
  }
  allows({ ownContents, ownUrl, mainFrame, permission, mediaTypes }) {
    this.lastCheck={ownContents,ownUrl,mainFrame,permission,mediaTypes,armed:this.valid()};
    return Boolean(this.valid() && ownContents && ownUrl && mainFrame && permission === 'media' && Array.isArray(mediaTypes) && mediaTypes.length === 1 && mediaTypes[0] === 'audio');
  }
}
